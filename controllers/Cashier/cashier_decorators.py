import logging
from functools import wraps

from django.db import DatabaseError
from django.shortcuts import render

from controllers.login.login.auth_decorators import staff_login_required


logger = logging.getLogger(__name__)


def cashier_required(view):
    @staff_login_required
    @wraps(view)
    def wrapped_view(request, *args, **kwargs):
        if request.staff_account['role_name'] != 'Cashier':
            return render(
                request,
                'Cashier/forbidden.html',
                {'account': request.staff_account},
                status=403,
            )
        try:
            return view(request, *args, **kwargs)
        except DatabaseError:
            logger.exception('Cashier database request failed at %s', request.path)
            return render(
                request,
                'Cashier/error.html',
                {'account': request.staff_account},
                status=503,
            )

    return wrapped_view
