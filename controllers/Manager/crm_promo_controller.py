from datetime import timedelta
from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from controllers.Manager.crm_promo_forms import (
    CustomerFilterForm,
    CustomerForm,
    PointAdjustmentForm,
    PromotionFilterForm,
    PromotionForm,
)
from controllers.Manager.manager_decorators import manager_required
from models.Manager.crm_promo_model import (
    CrmPromoNotFoundError,
    CrmPromoValidationError,
    adjust_customer_points,
    create_customer,
    create_promotion,
    customer_summary,
    get_customer,
    get_promotion,
    list_customers,
    list_loyalty_transactions,
    list_promotions,
    set_promotion_active,
    update_customer,
    update_promotion,
)


def _format_vnd(value):
    return f'{int(value or 0):,}'.replace(',', '.') + ' ₫'


# ---------------------------------------------------------------------------
# Khách hàng thành viên (customers)
# ---------------------------------------------------------------------------

@manager_required
def manager_customers(request):
    filter_form = CustomerFilterForm(request.GET or None)
    keyword = None
    if filter_form.is_valid():
        keyword = (filter_form.cleaned_data.get('keyword') or '').strip() or None

    customers = list_customers(keyword=keyword)
    summary = customer_summary()

    return render(
        request,
        'Manager/customer_list.html',
        {
            'account': request.staff_account,
            'active_section': 'customers',
            'filter_form': filter_form,
            'create_form': CustomerForm(),
            'customers': customers,
            'summary': summary,
        },
    )


@manager_required
@require_POST
def manager_customer_create(request):
    form = CustomerForm(request.POST)
    if form.is_valid():
        try:
            create_customer(form.cleaned_data)
        except CrmPromoValidationError as error:
            messages.error(request, error.message)
        else:
            messages.success(request, 'Đã thêm khách hàng thành viên mới.')
    else:
        for field_errors in form.errors.values():
            for err in field_errors:
                messages.error(request, err)
    return redirect('manager-customers')


@manager_required
def manager_customer_detail(request, customer_id):
    try:
        customer = get_customer(customer_id)
    except CrmPromoNotFoundError:
        messages.error(request, 'Không tìm thấy khách hàng.')
        return redirect('manager-customers')

    edit_form = CustomerForm(
        initial={
            'full_name': customer['full_name'],
            'phone': customer['phone'],
        }
    )
    adjust_form = PointAdjustmentForm()
    transactions = list_loyalty_transactions(customer_id)
    type_labels = {
        'EARN': 'Tích điểm',
        'REDEEM': 'Đổi điểm',
        'ADJUST': 'Điều chỉnh',
    }
    for row in transactions:
        pts = row['points_change']
        row['points_label'] = f'+{pts}' if pts > 0 else str(pts)
        row['is_positive'] = pts > 0
        row['type_label'] = type_labels.get(
            row['transaction_type'], row['transaction_type']
        )

    return render(
        request,
        'Manager/customer_detail.html',
        {
            'account': request.staff_account,
            'active_section': 'customers',
            'customer': customer,
            'edit_form': edit_form,
            'adjust_form': adjust_form,
            'transactions': transactions,
        },
    )


@manager_required
@require_POST
def manager_customer_edit(request, customer_id):
    form = CustomerForm(request.POST)
    if form.is_valid():
        try:
            update_customer(customer_id, form.cleaned_data)
        except CrmPromoNotFoundError:
            messages.error(request, 'Không tìm thấy khách hàng.')
            return redirect('manager-customers')
        except CrmPromoValidationError as error:
            messages.error(request, error.message)
        else:
            messages.success(request, 'Đã cập nhật thông tin khách hàng.')
    else:
        for field_errors in form.errors.values():
            for err in field_errors:
                messages.error(request, err)
    return redirect('manager-customer-detail', customer_id=customer_id)


@manager_required
@require_POST
def manager_customer_adjust_points(request, customer_id):
    form = PointAdjustmentForm(request.POST)
    if form.is_valid():
        try:
            adjust_customer_points(
                customer_id=customer_id,
                points_change=form.cleaned_data['points_change'],
                description=form.cleaned_data['description'],
                staff_id=request.staff_account['staff_id'],
            )
        except CrmPromoValidationError as error:
            messages.error(request, error.message)
        else:
            messages.success(request, 'Đã điều chỉnh điểm tích lũy thành công.')
    else:
        for field_errors in form.errors.values():
            for err in field_errors:
                messages.error(request, err)
    return redirect('manager-customer-detail', customer_id=customer_id)


# ---------------------------------------------------------------------------
# Khuyến mãi / Mã giảm giá (promotions)
# ---------------------------------------------------------------------------

@manager_required
def manager_promotions(request):
    filter_form = PromotionFilterForm(request.GET or None)
    state = None
    keyword = None
    if filter_form.is_valid():
        state = filter_form.cleaned_data.get('state') or None
        keyword = (filter_form.cleaned_data.get('keyword') or '').strip() or None

    promotions = list_promotions(state=state, keyword=keyword)
    for p in promotions:
        if p['discount_type'] == 'PERCENT':
            p['discount_label'] = f"{int(p['discount_value'])}%"
        else:
            p['discount_label'] = _format_vnd(p['discount_value'])
        p['min_order_formatted'] = _format_vnd(p['min_order_value'])
        p['max_discount_formatted'] = (
            _format_vnd(p['max_discount']) if p['max_discount'] is not None else 'Không giới hạn'
        )
        p['usage_label'] = (
            f"{p['used_count']} / {p['usage_limit']}"
            if p['usage_limit'] is not None
            else f"{p['used_count']} / ∞"
        )

    return render(
        request,
        'Manager/promotion_list.html',
        {
            'account': request.staff_account,
            'active_section': 'promotions',
            'filter_form': filter_form,
            'promotions': promotions,
        },
    )


@manager_required
def manager_promotion_create(request):
    today = timezone.localdate()
    form = PromotionForm(
        request.POST or None,
        initial={
            'start_date': today,
            'end_date': today + timedelta(days=30),
            'min_order_value': 0,
            'is_active': True,
        },
    )
    if request.method == 'POST' and form.is_valid():
        try:
            create_promotion(form.cleaned_data)
        except CrmPromoValidationError as error:
            form.add_error(error.field_name, error.message)
        else:
            messages.success(request, 'Đã tạo mã khuyến mãi mới.')
            return redirect('manager-promotions')

    return render(
        request,
        'Manager/promotion_form.html',
        {
            'account': request.staff_account,
            'active_section': 'promotions',
            'form': form,
            'page_title': 'Tạo mã khuyến mãi',
            'submit_label': 'Lưu mã khuyến mãi',
        },
    )


@manager_required
def manager_promotion_edit(request, promotion_id):
    try:
        promo = get_promotion(promotion_id)
    except CrmPromoNotFoundError:
        messages.error(request, 'Không tìm thấy mã khuyến mãi.')
        return redirect('manager-promotions')

    form = PromotionForm(
        request.POST or None,
        initial={
            'promo_code': promo['promo_code'],
            'promo_name': promo['promo_name'],
            'discount_type': promo['discount_type'],
            'discount_value': int(promo['discount_value']),
            'min_order_value': int(promo['min_order_value']),
            'max_discount': int(promo['max_discount']) if promo['max_discount'] is not None else None,
            'start_date': promo['start_date'],
            'end_date': promo['end_date'],
            'usage_limit': promo['usage_limit'],
            'is_active': promo['is_active'],
        },
    )
    if request.method == 'POST' and form.is_valid():
        try:
            update_promotion(promotion_id, form.cleaned_data)
        except CrmPromoValidationError as error:
            form.add_error(error.field_name, error.message)
        else:
            messages.success(request, 'Đã cập nhật mã khuyến mãi.')
            return redirect('manager-promotions')

    return render(
        request,
        'Manager/promotion_form.html',
        {
            'account': request.staff_account,
            'active_section': 'promotions',
            'form': form,
            'page_title': f"Sửa mã: {promo['promo_code']}",
            'submit_label': 'Cập nhật khuyến mãi',
        },
    )


@manager_required
@require_POST
def manager_promotion_toggle(request, promotion_id):
    try:
        promo = get_promotion(promotion_id)
        set_promotion_active(promotion_id, not promo['is_active'])
        state = 'bật' if not promo['is_active'] else 'tắt'
        messages.success(request, f'Đã {state} mã "{promo["promo_code"]}".')
    except CrmPromoNotFoundError:
        messages.error(request, 'Không tìm thấy mã khuyến mãi.')
    return redirect('manager-promotions')