from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect, render

from models.login.login.auth_user_model import authenticate_user
from models.login.role_model import (
    PERMISSION_LABELS,
    ROLE_DESCRIPTIONS,
    ROLE_PERMISSIONS,
    ROLE_SLUGS,
    ROLE_WORKSPACE_TITLES,
)
from .auth_decorators import staff_login_required
from .login_form import LoginForm


def login_view(request):
    if request.session.get('user_id') is not None:
        return redirect('dashboard')

    form = LoginForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        account = authenticate_user(
            form.cleaned_data['username'],
            form.cleaned_data['password'],
        )
        if account is None:
            form.add_error(
                None,
                'Thông tin đăng nhập không đúng hoặc tài khoản không hoạt động.',
            )
        else:
            request.session.cycle_key()
            request.session['user_id'] = account['user_id']
            request.session['role_id'] = account['role_id']
            request.session.set_expiry(settings.SESSION_COOKIE_AGE)
            messages.success(request, f'Xin chào {account["full_name"]}.')
            return redirect(
                'role-workspace',
                role_slug=ROLE_SLUGS[account['role_name']],
            )

    return render(request, 'login/login/login.html', {'form': form})


@staff_login_required
def dashboard_view(request):
    return redirect(
        'role-workspace',
        role_slug=ROLE_SLUGS[request.staff_account['role_name']],
    )


@staff_login_required
def workspace_view(request, role_slug):
    account = request.staff_account
    if ROLE_SLUGS.get(account['role_name']) != role_slug:
        return render(request, 'login/forbidden.html', status=403)
    if account['role_name'] == 'Owner':
        return redirect('owner-dashboard')
    if account['role_name'] == 'Manager':
        return redirect('manager-dashboard')
    if account['role_name'] == 'Cashier':
        return redirect('cashier-pos')
    if account['role_name'] == 'Order':
        return redirect('order-pos')
    if account['role_name'] == 'Barista':
        return redirect('barista-kds')

    permissions = [
        label
        for permission, label in PERMISSION_LABELS.items()
        if permission in ROLE_PERMISSIONS.get(account['role_name'], ())
    ]
    return render(
        request,
        'login/login/dashboard.html',
        {
            'account': account,
            'workspace_title': ROLE_WORKSPACE_TITLES[account['role_name']],
            'role_description': ROLE_DESCRIPTIONS[account['role_name']],
            'permissions': permissions,
            'can_manage_accounts': 'accounts.manage' in ROLE_PERMISSIONS.get(
                account['role_name'],
                (),
            ),
        },
    )
