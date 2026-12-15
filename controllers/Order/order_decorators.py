import logging
from functools import wraps

from django.db import DatabaseError
from django.http import JsonResponse
from django.shortcuts import render

from controllers.login.login.auth_decorators import staff_login_required

logger = logging.getLogger(__name__)

ALLOWED_ORDER_ROLES = ('Order', 'Manager', 'Owner')


def order_required(view):
    @staff_login_required
    @wraps(view)
    def wrapped_view(request, *args, **kwargs):
        if request.staff_account['role_name'] not in ALLOWED_ORDER_ROLES:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'ok': False, 'error': 'Bạn không có quyền truy cập phân hệ Order.'}, status=403)
            return render(
                request,
                'Order/forbidden.html',
                {'account': request.staff_account},
                status=403,
            )
        try:
            return view(request, *args, **kwargs)
        except DatabaseError:
            logger.exception('Order database request failed at %s', request.path)
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'ok': False, 'error': 'Lỗi kết nối cơ sở dữ liệu.'}, status=503)
            return render(
                request,
                'Order/forbidden.html',
                {'account': request.staff_account, 'is_db_error': True},
                status=503,
            )

    return wrapped_view