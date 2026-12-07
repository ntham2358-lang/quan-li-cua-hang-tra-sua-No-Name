from django.contrib import messages
from django.shortcuts import redirect, render

from models.login.createAccount.create_account_model import (
    DuplicateAccountError,
    create_staff_account,
)
from controllers.login.login.auth_decorators import permission_required
from .create_account_form import StaffAccountCreationForm


@permission_required('accounts.manage')
def account_create_view(request):
    account = request.staff_account
    form = StaffAccountCreationForm(
        request.POST or None,
        can_assign_owner=account['role_name'] == 'Owner',
    )
    if request.method == 'POST' and form.is_valid():
        try:
            create_staff_account(account['role_name'], form.cleaned_data)
        except DuplicateAccountError as error:
            form.add_error(error.field_name, 'Giá trị này đã được sử dụng.')
        else:
            messages.success(request, 'Đã tạo tài khoản nhân viên.')
            if account['role_name'] == 'Owner':
                return redirect('owner-dashboard')
            if account['role_name'] == 'Manager':
                return redirect('manager-dashboard')
            return redirect('account-create')

    return render(
        request,
        (
            'Owner/account_create.html'
            if account['role_name'] == 'Owner'
            else 'login/createAccount/create_account.html'
        ),
        {
            'account': account,
            'form': form,
            'active_section': 'accounts',
        },
    )
