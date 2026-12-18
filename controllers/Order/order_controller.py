import json
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from controllers.Order.order_decorators import order_required
from models.Order.order_pos_model import (
    OrderNotFoundError,
    OrderValidationError,
    cancel_order_by_staff,
    create_pos_order,
    get_menu_data,
    list_ready_orders_today,
    list_recent_orders,
)


def _format_vnd(value):
    return f'{int(value or 0):,}'.replace(',', '.') + ' ₫'


@order_required
def order_pos_view(request):
    status_filter = request.GET.get('status', 'all')
    menu = get_menu_data()
    orders = list_recent_orders(status_filter=status_filter)

    for order in orders:
        order['total_formatted'] = _format_vnd(order['total_amount'])
        for item in order['items']:
            item['line_total_formatted'] = _format_vnd(item['line_total'])

    return render(
        request,
        'Order/pos.html',
        {
            'account': request.staff_account,
            'categories': menu['categories'],
            'products_json': json.dumps(menu['products'], ensure_ascii=False),
            'sizes_json': json.dumps(menu['sizes'], ensure_ascii=False),
            'toppings_json': json.dumps(menu['toppings'], ensure_ascii=False),
            'sizes': menu['sizes'],
            'toppings': menu['toppings'],
            'orders': orders,
            'status_filter': status_filter,
        },
    )


@order_required
@require_POST
def order_create_api(request):
    try:
        payload = json.loads(request.body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({'ok': False, 'error': 'Dữ liệu gửi lên không hợp lệ.'}, status=400)

    items = payload.get('items', [])
    order_note = payload.get('order_note', '')

    try:
        order_id = create_pos_order(
            staff_id=request.staff_account['staff_id'],
            user_id=request.staff_account['user_id'],
            items=items,
            order_note=order_note,
            ip_address=request.META.get('REMOTE_ADDR') or None,
        )
    except OrderValidationError as err:
        return JsonResponse({'ok': False, 'error': err.message}, status=400)

    return JsonResponse(
        {
            'ok': True,
            'order_id': order_id,
            'order_code': f'#{order_id:05d}',
            'message': f'Đã tạo đơn #{order_id:05d} (Chờ thanh toán) và chuyển sang Thu ngân!',
        }
    )


@order_required
@require_POST
def order_cancel_view(request, order_id):
    reason = request.POST.get('reason', '').strip()
    try:
        cancel_order_by_staff(
            order_id=order_id,
            reason=reason,
            user_id=request.staff_account['user_id'],
            ip_address=request.META.get('REMOTE_ADDR') or None,
        )
    except OrderNotFoundError:
        messages.error(request, f'Không tìm thấy đơn hàng #{order_id:05d}.')
    except OrderValidationError as err:
        messages.error(request, err.message)
    else:
        messages.success(request, f'Đã hủy đơn hàng #{order_id:05d}.')

    return redirect('order-pos')
@order_required
def order_ready_notifications_api(request):
    ready_orders = list_ready_orders_today()
    return JsonResponse(
        {
            'ok': True,
            'ready_orders': ready_orders,
            'count': len(ready_orders),
        }
    )