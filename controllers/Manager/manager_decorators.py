import logging
from functools import wraps

from django.db import DatabaseError
from django.shortcuts import render

from controllers.login.login.auth_decorators import staff_login_required


logger = logging.getLogger(__name__)


def manager_required(view):
    """Chỉ cho phép tài khoản role Manager truy cập khu vực quản trị."""

    @staff_login_required
    @wraps(view)
    def wrapped_view(request, *args, **kwargs):
        if request.staff_account['role_name'] != 'Manager':
            return render(
                request,
                'Manager/forbidden.html',
                {'account': request.staff_account},
                status=403,
            )
        try:
            return view(request, *args, **kwargs)
        except DatabaseError:
            logger.exception(
                'Manager database request failed at %s', request.path
            )
            return render(
                request,
                'Manager/error.html',
                {'account': request.staff_account},
                status=503,
            )

    return wrapped_view
