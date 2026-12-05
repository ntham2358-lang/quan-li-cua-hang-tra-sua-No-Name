from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect, render

from models.login.login.auth_user_model import get_current_account
from models.login.role_model import has_permission


def staff_login_required(view):
    @wraps(view)
    def wrapped_view(request, *args, **kwargs):
        user_id = request.session.get('user_id')
        if user_id is None:
            return redirect('login')

        account = get_current_account(user_id)
        if account is None:
            request.session.flush()
            messages.info(request, 'Phiên đăng nhập đã hết hạn hoặc tài khoản không còn hoạt động.')
            return redirect('login')

        if request.session.get('role_id') != account['role_id']:
            request.session.flush()
            messages.info(request, 'Vai trò đã thay đổi. Vui lòng đăng nhập lại.')
            return redirect('login')

        request.staff_account = account
        request.session.set_expiry(settings.SESSION_COOKIE_AGE)
        return view(request, *args, **kwargs)

    return wrapped_view


def permission_required(permission):
    def decorator(view):
        @staff_login_required
        @wraps(view)
        def wrapped_view(request, *args, **kwargs):
            if not has_permission(
                request.staff_account['role_name'],
                permission,
            ):
                return render(
                    request,
                    'login/forbidden.html',
                    status=403,
                )
            return view(request, *args, **kwargs)

        return wrapped_view

    return decorator
