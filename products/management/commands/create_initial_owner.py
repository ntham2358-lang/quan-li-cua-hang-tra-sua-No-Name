from getpass import getpass

from django.core.management.base import BaseCommand, CommandError

from models.login.createAccount.create_account_model import (
    DuplicateAccountError,
    OwnerAlreadyExistsError,
    create_initial_owner_account,
)
from controllers.login.createAccount.create_account_form import (
    StaffAccountCreationForm,
)


class Command(BaseCommand):
    help = 'Create the first Owner account when the database has no Owner.'

    def handle(self, *args, **options):
        full_name = input('Họ và tên: ').strip()
        phone = input('Số điện thoại: ').strip()
        email = input('Email (để trống nếu không có): ').strip()
        username = input('Tên đăng nhập: ').strip()
        password = getpass('Mật khẩu: ')
        password_confirm = getpass('Nhập lại mật khẩu: ')

        if password != password_confirm:
            raise CommandError('Mật khẩu nhập lại không khớp.')

        form = StaffAccountCreationForm(
            data={
                'full_name': full_name,
                'phone': phone,
                'email': email,
                'username': username,
                'role_name': 'Owner',
                'password': password,
                'password_confirm': password_confirm,
            },
            can_assign_owner=True,
        )
        if not form.is_valid():
            errors = '; '.join(
                str(error)
                for field_errors in form.errors.values()
                for error in field_errors
            )
            raise CommandError(errors)

        try:
            create_initial_owner_account(form.cleaned_data)
        except OwnerAlreadyExistsError as error:
            raise CommandError('An Owner account already exists.') from error
        except DuplicateAccountError as error:
            raise CommandError(
                f'The {error.field_name} is already in use.'
            ) from error
        except RuntimeError as error:
            raise CommandError(str(error)) from error

        self.stdout.write(self.style.SUCCESS('Owner account created.'))
