import logging
from functools import wraps

from django.db import DatabaseError
from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from controllers.login.login.auth_decorators import staff_login_required
from models.Bartender.kds_model import (
    get_kds_orders,
    update_kds_order_status,
)

logger = logging.getLogger(__name__)

VALID_KDS_STATES = ('all', 'pending', 'making', 'done')
NEXT_ORDER_STATES = {
    'making': ('Đã thanh toán', 'Đang pha chế'),
    'done': ('Đang pha chế', 'Đã xong'),
}


def barista_required(view):
    @staff_login_required
    @wraps(view)
    def wrapped_view(request, *args, **kwargs):
        if request.staff_account['role_name'] != 'Barista':
            return render(
                request,
                'login/forbidden.html',
                status=403,
            )
        try:
            return view(request, *args, **kwargs)
        except DatabaseError:
            logger.exception('Barista database request failed at %s', request.path)
            return render(
                request,
                'Barista/error.html',
                {'account': request.staff_account},
                status=503,
            )

    return wrapped_view


@barista_required
def barista_kds(request):
    state = request.GET.get('state', 'all')
    if state not in VALID_KDS_STATES:
        state = 'all'
    orders = get_kds_orders(state)
    return render(
        request,
        'Barista/kds.html',
        {
            'account': request.staff_account,
            'orders': orders,
            'current_state': state,
            'state_choices': (
                ('all', 'Tất cả'),
                ('pending', 'Chờ pha'),
                ('making', 'Đang pha'),
                ('done', 'Đã xong'),
            ),
        },
    )


@barista_required
@require_POST
def barista_order_status(request, order_id):
    next_state = request.POST.get('state')
    if next_state not in NEXT_ORDER_STATES:
        messages.error(request, 'Trạng thái pha chế không hợp lệ.')
        return redirect('barista-kds')

    current_status, next_status = NEXT_ORDER_STATES[next_state]
    if update_kds_order_status(order_id, current_status, next_status):
        messages.success(request, f'Đã cập nhật đơn #{order_id:05d}.')
    else:
        messages.error(
            request,
            f'Không thể cập nhật đơn #{order_id:05d}; đơn có thể đã được xử lý.',
        )
    return redirect('barista-kds')
