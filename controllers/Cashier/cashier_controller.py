from urllib.parse import urlencode

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from controllers.Cashier.cashier_decorators import cashier_required
from controllers.Cashier.cashier_forms import (
    CustomerAttachForm,
    OrderCancelForm,
    PaymentConfirmForm,
    PaymentHistoryFilterForm,
    PromotionApplyForm,
)
from models.Cashier.cashier_order_model import (
    ORDER_STATUS_CANCELLED,
    ORDER_STATUS_PENDING,
    PAYMENT_METHOD_CASH,
    PAYMENT_METHOD_QR,
    CashierNotFoundError,
    CashierValidationError,
    apply_promotion,
    attach_customer_by_phone,
    cancel_unpaid_order,
    complete_order_payment,
    detach_customer_from_order,
    get_cashier_summary,
    get_order_detail,
    list_active_promotions,
    list_orders,
    list_payment_history,
    remove_promotion,
)


VALID_POS_TABS = ('pending', 'paid_today', 'cancelled', 'all')


def _format_vnd(value):
    return f'{int(value or 0):,}'.replace(',', '.') + ' ₫'


def _format_summary(summary):
    for key in ('pending_total', 'today_revenue', 'today_cash', 'today_qr'):
        summary[f'{key}_formatted'] = _format_vnd(summary[key])
    return summary


def _status_badge_class(order_status):
    mapping = {
        ORDER_STATUS_PENDING: 'pending',
        'Đã thanh toán': 'paid',
        'Đang pha chế': 'preparing',
        'Đã xong': 'done',
        ORDER_STATUS_CANCELLED: 'cancelled',
    }
    return mapping.get(order_status, 'neutral')


def _enrich_order_list(orders):
    for order in orders:
        order['subtotal_formatted'] = _format_vnd(order['subtotal_amount'])
        order['discount_formatted'] = _format_vnd(order['discount_amount'])
        order['total_formatted'] = _format_vnd(order['total_amount'])
        order['status_class'] = _status_badge_class(order['order_status'])
        order['code'] = f"#{order['order_id']:05d}"
    return orders


def _enrich_order_detail(order):
    order['subtotal_formatted'] = _format_vnd(order['subtotal_amount'])
    order['discount_formatted'] = _format_vnd(order['discount_amount'])
    order['total_formatted'] = _format_vnd(order['total_amount'])
    order['amount_paid_formatted'] = _format_vnd(order.get('amount_paid'))
    order['cash_received_formatted'] = _format_vnd(order.get('cash_received'))
    order['change_amount_formatted'] = _format_vnd(order.get('change_amount'))
    order['total_int'] = int(order['total_amount'] or 0)
    order['status_class'] = _status_badge_class(order['order_status'])
    order['is_pending'] = order['order_status'] == ORDER_STATUS_PENDING
    order['is_paid'] = order.get('payment_id') is not None
    order['is_cancelled'] = order['order_status'] == ORDER_STATUS_CANCELLED
    order['code'] = f"#{order['order_id']:05d}"
    order['invoice_code'] = (
        f"HD-{order['payment_id']:06d}"
        if order.get('payment_id')
        else f"TAM-{order['order_id']:05d}"
    )

    for item in order.get('items', []):
        item['unit_price_formatted'] = _format_vnd(item['unit_price'])
        item['line_total_formatted'] = _format_vnd(item['line_total'])
        item['base_price_formatted'] = _format_vnd(item['base_price_snapshot'])
        item['size_price_formatted'] = _format_vnd(item['size_price_snapshot'])
        for topping in item.get('toppings', []):
            topping['price_formatted'] = _format_vnd(topping['price_snapshot'])

    return order


def _enrich_promotions(promotions):
    for promo in promotions:
        promo['min_order_formatted'] = _format_vnd(promo['min_order_value'])
        promo['estimated_discount_formatted'] = _format_vnd(
            promo['estimated_discount']
        )
        promo['shortfall_formatted'] = _format_vnd(promo['shortfall'])
        if promo['discount_type'] == 'PERCENT':
            pct = int(promo['discount_value']) if promo['discount_value'] == int(promo['discount_value']) else promo['discount_value']
            label = f'Giảm {pct}%'
            if promo['max_discount'] is not None:
                label += f" (tối đa {_format_vnd(promo['max_discount'])})"
            promo['benefit_label'] = label
        else:
            promo['benefit_label'] = f"Giảm {_format_vnd(promo['discount_value'])}"
    return promotions


def _pos_redirect(order_id=None, tab='pending', keyword=''):
    params = {}
    if tab and tab != 'pending':
        params['tab'] = tab
    if keyword:
        params['q'] = keyword
    if order_id is not None:
        params['order_id'] = order_id
    base_url = reverse('cashier-pos')
    if params:
        return redirect(f'{base_url}?{urlencode(params)}')
    return redirect(base_url)


@cashier_required
def cashier_pos(request):
    tab = request.GET.get('tab', 'pending')
    if tab not in VALID_POS_TABS:
        tab = 'pending'
    keyword = request.GET.get('q', '').strip()
    raw_order_id = request.GET.get('order_id', '').strip()

    summary = _format_summary(get_cashier_summary())
    orders = _enrich_order_list(list_orders(status_filter=tab, keyword=keyword))

    selected_order_id = None
    if raw_order_id.isdigit():
        selected_order_id = int(raw_order_id)
    elif orders:
        selected_order_id = orders[0]['order_id']

    selected_order = None
    active_promotions = []
    order_not_found = False

    if selected_order_id is not None:
        try:
            selected_order = _enrich_order_detail(
                get_order_detail(selected_order_id)
            )
            if selected_order['is_pending']:
                active_promotions = _enrich_promotions(
                    list_active_promotions(selected_order['subtotal_amount'])
                )
        except CashierNotFoundError:
            order_not_found = True

    return render(
        request,
        'Cashier/pos.html',
        {
            'account': request.staff_account,
            'active_section': 'pos',
            'summary': summary,
            'orders': orders,
            'selected_order': selected_order,
            'order_not_found': order_not_found,
            'active_promotions': active_promotions,
            'current_tab': tab,
            'keyword': keyword,
            'promo_form': PromotionApplyForm(),
            'customer_form': CustomerAttachForm(),
            'payment_form': PaymentConfirmForm(),
            'cancel_form': OrderCancelForm(),
            'payment_method_cash': PAYMENT_METHOD_CASH,
            'payment_method_qr': PAYMENT_METHOD_QR,
        },
    )


@cashier_required
@require_POST
def cashier_apply_promotion(request, order_id):
    tab = request.POST.get('tab', 'pending')
    keyword = request.POST.get('q', '').strip()
    form = PromotionApplyForm(request.POST)
    if not form.is_valid():
        for error_list in form.errors.values():
            for err in error_list:
                messages.error(request, err)
        return _pos_redirect(order_id=order_id, tab=tab, keyword=keyword)

    try:
        discount = apply_promotion(
            order_id=order_id,
            promo_code=form.cleaned_data['promo_code'],
            user_id=request.staff_account['user_id'],
            ip_address=request.META.get('REMOTE_ADDR') or None,
        )
    except CashierNotFoundError:
        messages.error(request, f'Không tìm thấy đơn hàng #{order_id:05d}.')
        return _pos_redirect(tab=tab, keyword=keyword)
    except CashierValidationError as error:
        messages.error(request, error.message)
    else:
        messages.success(
            request,
            f"Đã áp dụng mã {form.cleaned_data['promo_code']} — giảm {_format_vnd(discount)}.",
        )
    return _pos_redirect(order_id=order_id, tab=tab, keyword=keyword)


@cashier_required
@require_POST
def cashier_remove_promotion(request, order_id):
    tab = request.POST.get('tab', 'pending')
    keyword = request.POST.get('q', '').strip()
    try:
        remove_promotion(
            order_id=order_id,
            user_id=request.staff_account['user_id'],
            ip_address=request.META.get('REMOTE_ADDR') or None,
        )
    except CashierNotFoundError:
        messages.error(request, f'Không tìm thấy đơn hàng #{order_id:05d}.')
        return _pos_redirect(tab=tab, keyword=keyword)
    except CashierValidationError as error:
        messages.error(request, error.message)
    else:
        messages.success(request, 'Đã gỡ mã khuyến mãi khỏi đơn hàng.')
    return _pos_redirect(order_id=order_id, tab=tab, keyword=keyword)


@cashier_required
@require_POST
def cashier_attach_customer(request, order_id):
    tab = request.POST.get('tab', 'pending')
    keyword = request.POST.get('q', '').strip()
    form = CustomerAttachForm(request.POST)
    if not form.is_valid():
        for error_list in form.errors.values():
            for err in error_list:
                messages.error(request, err)
        return _pos_redirect(order_id=order_id, tab=tab, keyword=keyword)

    try:
        customer = attach_customer_by_phone(
            order_id=order_id,
            phone=form.cleaned_data['phone'],
            user_id=request.staff_account['user_id'],
            ip_address=request.META.get('REMOTE_ADDR') or None,
        )
    except CashierNotFoundError:
        messages.error(request, f'Không tìm thấy đơn hàng #{order_id:05d}.')
        return _pos_redirect(tab=tab, keyword=keyword)
    except CashierValidationError as error:
        messages.error(request, error.message)
    else:
        messages.success(
            request,
            f"Đã gắn khách hàng {customer['full_name']} ({customer['phone']}).",
        )
    return _pos_redirect(order_id=order_id, tab=tab, keyword=keyword)


@cashier_required
@require_POST
def cashier_detach_customer(request, order_id):
    tab = request.POST.get('tab', 'pending')
    keyword = request.POST.get('q', '').strip()
    try:
        detach_customer_from_order(
            order_id=order_id,
            user_id=request.staff_account['user_id'],
            ip_address=request.META.get('REMOTE_ADDR') or None,
        )
    except CashierNotFoundError:
        messages.error(request, f'Không tìm thấy đơn hàng #{order_id:05d}.')
        return _pos_redirect(tab=tab, keyword=keyword)
    except CashierValidationError as error:
        messages.error(request, error.message)
    else:
        messages.success(request, 'Đã gỡ thông tin khách hàng khỏi đơn.')
    return _pos_redirect(order_id=order_id, tab=tab, keyword=keyword)


@cashier_required
@require_POST
def cashier_complete_payment(request, order_id):
    tab = request.POST.get('tab', 'pending')
    keyword = request.POST.get('q', '').strip()
    form = PaymentConfirmForm(request.POST)
    if not form.is_valid():
        for error_list in form.errors.values():
            for err in error_list:
                messages.error(request, err)
        return _pos_redirect(order_id=order_id, tab=tab, keyword=keyword)

    try:
        payment_id = complete_order_payment(
            order_id=order_id,
            payment_method=form.cleaned_data['payment_method'],
            cash_received=form.cleaned_data['cash_received'],
            transaction_ref=form.cleaned_data['transaction_ref'],
            user_id=request.staff_account['user_id'],
            cashier_staff_id=request.staff_account['staff_id'],
            ip_address=request.META.get('REMOTE_ADDR') or None,
        )
    except CashierNotFoundError:
        messages.error(request, f'Không tìm thấy đơn hàng #{order_id:05d}.')
        return _pos_redirect(tab=tab, keyword=keyword)
    except CashierValidationError as error:
        messages.error(request, error.message)
        return _pos_redirect(order_id=order_id, tab=tab, keyword=keyword)

    messages.success(
        request,
        f'Thanh toán thành công đơn #{order_id:05d} (Hóa đơn HD-{payment_id:06d}). Sẵn sàng in hóa đơn!',
    )
    receipt_url = reverse('cashier-receipt', kwargs={'order_id': order_id})
    return redirect(f'{receipt_url}?paid=1')


@cashier_required
@require_POST
def cashier_cancel_order(request, order_id):
    tab = request.POST.get('tab', 'pending')
    keyword = request.POST.get('q', '').strip()
    form = OrderCancelForm(request.POST)
    if not form.is_valid():
        for error_list in form.errors.values():
            for err in error_list:
                messages.error(request, err)
        return _pos_redirect(order_id=order_id, tab=tab, keyword=keyword)

    try:
        cancel_unpaid_order(
            order_id=order_id,
            reason=form.cleaned_data['reason'],
            user_id=request.staff_account['user_id'],
            ip_address=request.META.get('REMOTE_ADDR') or None,
        )
    except CashierNotFoundError:
        messages.error(request, f'Không tìm thấy đơn hàng #{order_id:05d}.')
    except CashierValidationError as error:
        messages.error(request, error.message)
        return _pos_redirect(order_id=order_id, tab=tab, keyword=keyword)
    else:
        messages.success(request, f'Đã hủy đơn hàng #{order_id:05d}.')
    return _pos_redirect(tab=tab, keyword=keyword)


@cashier_required
def cashier_receipt(request, order_id):
    summary = _format_summary(get_cashier_summary())
    try:
        order = _enrich_order_detail(get_order_detail(order_id))
    except CashierNotFoundError as error:
        raise Http404('Không tìm thấy hóa đơn.') from error

    return render(
        request,
        'Cashier/receipt.html',
        {
            'account': request.staff_account,
            'active_section': 'pos' if request.GET.get('from') != 'history' else 'history',
            'summary': summary,
            'order': order,
            'just_paid': request.GET.get('paid') == '1',
        },
    )


@cashier_required
def cashier_history(request):
    summary = _format_summary(get_cashier_summary())
    form = PaymentHistoryFilterForm(request.GET or None)
    history = None

    if form.is_valid():
        history = list_payment_history(
            start_date=form.cleaned_data.get('start_date'),
            end_date=form.cleaned_data.get('end_date'),
            payment_method=form.cleaned_data.get('payment_method') or None,
            keyword=form.cleaned_data.get('keyword') or None,
        )
        for row in history['rows']:
            row['code'] = f"#{row['order_id']:05d}"
            row['invoice_code'] = f"HD-{row['payment_id']:06d}"
            row['subtotal_formatted'] = _format_vnd(row['subtotal_amount'])
            row['discount_formatted'] = _format_vnd(row['discount_amount'])
            row['amount_paid_formatted'] = _format_vnd(row['amount_paid'])
            row['status_class'] = _status_badge_class(row['order_status'])
        for key in ('total_collected', 'total_discount', 'cash_total', 'qr_total'):
            history['totals'][f'{key}_formatted'] = _format_vnd(
                history['totals'][key]
            )

    return render(
        request,
        'Cashier/history.html',
        {
            'account': request.staff_account,
            'active_section': 'history',
            'summary': summary,
            'form': form,
            'history': history,
        },
    )
