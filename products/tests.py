from contextlib import nullcontext
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import bcrypt
from django.db import DatabaseError
from django.test import SimpleTestCase, override_settings

from controllers.login.createAccount.create_account_form import (
    StaffAccountCreationForm,
)
from controllers.Owner.owner_forms import RevenueFilterForm
from models.Owner.approval_model import (
    ApprovalNotPendingError,
    resolve_approval,
)
from models.login.login.auth_user_model import authenticate_user
from models.login.role_model import can_assign_role, has_permission


class AuthenticationServiceTests(SimpleTestCase):
    def setUp(self):
        self.columns = (
            'user_id',
            'staff_id',
            'role_id',
            'username',
            'password_hash',
            'status',
            'failed_attempts',
            'locked_until',
            'role_name',
            'full_name',
            'staff_status',
        )

    def make_cursor(self, account_values):
        cursor = MagicMock()
        cursor.description = [
            SimpleNamespace(name=column) for column in self.columns
        ]
        cursor.fetchone.return_value = account_values
        cursor_context = MagicMock()
        cursor_context.__enter__.return_value = cursor
        return cursor, cursor_context

    def test_successful_login_checks_bcrypt_and_records_login(self):
        password_hash = bcrypt.hashpw(
            b'Correct horse battery staple 2026!',
            bcrypt.gensalt(rounds=4),
        ).decode('ascii')
        cursor, cursor_context = self.make_cursor((
            7,
            3,
            2,
            'staff-user',
            password_hash,
            'Active',
            2,
            None,
            'Manager',
            'Staff Member',
            'Đang làm việc',
        ))

        with (
            patch(
                'models.login.login.auth_user_model.transaction.atomic',
                return_value=nullcontext(),
            ),
            patch('models.login.login.auth_user_model.connection') as database,
        ):
            database.cursor.return_value = cursor_context
            account = authenticate_user(
                'staff-user',
                'Correct horse battery staple 2026!',
            )

        self.assertEqual(account['user_id'], 7)
        self.assertEqual(account['role_name'], 'Manager')
        self.assertNotIn('password_hash', account)
        self.assertIn('last_login = %s', cursor.execute.call_args.args[0])

    def test_fifth_invalid_password_locks_the_account(self):
        password_hash = bcrypt.hashpw(
            b'Correct horse battery staple 2026!',
            bcrypt.gensalt(rounds=4),
        ).decode('ascii')
        cursor, cursor_context = self.make_cursor((
            7,
            3,
            2,
            'staff-user',
            password_hash,
            'Active',
            4,
            None,
            'Manager',
            'Staff Member',
            'Đang làm việc',
        ))

        with (
            patch(
                'models.login.login.auth_user_model.transaction.atomic',
                return_value=nullcontext(),
            ),
            patch('models.login.login.auth_user_model.connection') as database,
        ):
            database.cursor.return_value = cursor_context
            account = authenticate_user('staff-user', 'incorrect password')

        self.assertIsNone(account)
        update_parameters = cursor.execute.call_args.args[1]
        self.assertEqual(update_parameters[0:2], [5, 'Locked'])
        self.assertEqual(update_parameters[3], 7)


class RolePermissionTests(SimpleTestCase):
    def test_role_permissions_match_staff_workflows(self):
        self.assertTrue(has_permission('Order', 'orders.create'))
        self.assertFalse(has_permission('Order', 'payments.process'))
        self.assertTrue(has_permission('Cashier', 'payments.process'))
        self.assertFalse(has_permission('Cashier', 'kitchen.update'))
        self.assertTrue(has_permission('Barista', 'kitchen.update'))
        self.assertFalse(has_permission('Barista', 'orders.create'))

    def test_only_owner_can_assign_owner_role(self):
        self.assertTrue(can_assign_role('Owner', 'Owner'))
        self.assertFalse(can_assign_role('Manager', 'Owner'))
        self.assertTrue(can_assign_role('Manager', 'Cashier'))
        self.assertFalse(can_assign_role('Order', 'Manager'))

    def test_account_form_hides_owner_role_from_managers(self):
        manager_form = StaffAccountCreationForm(can_assign_owner=False)
        owner_form = StaffAccountCreationForm(can_assign_owner=True)

        self.assertNotIn(
            ('Owner', 'Chủ cửa hàng'),
            manager_form.fields['role_name'].choices,
        )
        self.assertIn(
            ('Owner', 'Chủ cửa hàng'),
            owner_form.fields['role_name'].choices,
        )


@override_settings(ALLOWED_HOSTS=['testserver'])
class LoginPageTests(SimpleTestCase):
    def test_login_form_is_served(self):
        response = self.client.get('/login/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Đăng nhập')


class OwnerRevenueFilterTests(SimpleTestCase):
    def test_rejects_reversed_date_range(self):
        form = RevenueFilterForm({
            'start_date': '2026-04-10',
            'end_date': '2026-04-09',
            'payment_method': 'all',
        })

        self.assertFalse(form.is_valid())
        self.assertIn(
            'Ngày kết thúc phải sau hoặc bằng ngày bắt đầu.',
            form.non_field_errors(),
        )

    def test_rejects_date_ranges_longer_than_one_year(self):
        form = RevenueFilterForm({
            'start_date': '2025-01-01',
            'end_date': '2026-01-03',
            'payment_method': 'all',
        })

        self.assertFalse(form.is_valid())

    def test_accepts_valid_date_range_and_payment_method(self):
        form = RevenueFilterForm({
            'start_date': '2026-04-01',
            'end_date': '2026-04-07',
            'payment_method': 'Chuyển khoản QR',
        })

        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data['start_date'], date(2026, 4, 1))


class OwnerAuthorizationTests(SimpleTestCase):
    def make_request(self, path, account):
        from django.test import RequestFactory

        request = RequestFactory().get(path)
        request.session = SimpleNamespace(
            get=lambda key, default=None: {
                'user_id': account['user_id'],
                'role_id': account['role_id'],
            }.get(key, default),
            set_expiry=MagicMock(),
        )
        request._messages = []
        return request

    @patch('controllers.login.login.auth_decorators.get_current_account')
    def test_owner_can_open_owner_dashboard(self, get_current_account_mock):
        from controllers.Owner.owner_controller import owner_dashboard

        get_current_account_mock.return_value = {
            'user_id': 1,
            'staff_id': 2,
            'role_id': 3,
            'role_name': 'Owner',
            'full_name': 'Shop Owner',
        }
        dashboard_data = {
            'today': {
                'net_revenue': 0,
                'paid_orders': 0,
                'total_discount': 0,
                'net_revenue_formatted': '0 ₫',
                'total_discount_formatted': '0 ₫',
            },
            'today_label': '07/04/2026',
            'pending_count': 0,
            'pending_approvals': [],
            'recent_decisions': [],
            'chart': [],
            'chart_json': [],
        }

        with patch(
            'controllers.Owner.owner_controller.get_owner_dashboard',
            return_value=dashboard_data,
        ):
            response = owner_dashboard(
                self.make_request('/owner/', get_current_account_mock.return_value)
            )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Bảng điều khiển')
        self.assertContains(response, 'Báo cáo doanh thu')

    @patch('controllers.login.login.auth_decorators.get_current_account')
    def test_non_owner_is_denied_from_owner_dashboard(self, get_current_account_mock):
        from controllers.Owner.owner_controller import owner_dashboard

        account = {
            'user_id': 1,
            'staff_id': 2,
            'role_id': 3,
            'role_name': 'Manager',
            'full_name': 'Shop Manager',
        }
        get_current_account_mock.return_value = account

        response = owner_dashboard(self.make_request('/owner/', account))

        self.assertEqual(response.status_code, 403)
        self.assertContains(
            response,
            'Tính năng chỉ dành cho Chủ cửa hàng',
            status_code=403,
        )

    @patch('controllers.login.login.auth_decorators.get_current_account')
    def test_database_failure_has_an_explicit_owner_error_page(
        self,
        get_current_account_mock,
    ):
        from controllers.Owner.owner_controller import owner_dashboard

        account = {
            'user_id': 1,
            'staff_id': 2,
            'role_id': 3,
            'role_name': 'Owner',
            'full_name': 'Shop Owner',
        }
        get_current_account_mock.return_value = account
        with (
            patch(
                'controllers.Owner.owner_controller.get_owner_dashboard',
                side_effect=DatabaseError('database unavailable'),
            ),
            self.assertLogs('controllers.Owner.owner_decorators', level='ERROR'),
        ):
            response = owner_dashboard(self.make_request('/owner/', account))

        self.assertEqual(response.status_code, 503)
        self.assertContains(response, 'Không thể tải dữ liệu cửa hàng', status_code=503)


class OwnerApprovalModelTests(SimpleTestCase):
    def setUp(self):
        self.cursor = MagicMock()
        cursor_context = MagicMock()
        cursor_context.__enter__.return_value = self.cursor
        self.cursor_context = cursor_context

    def test_decision_and_audit_log_are_written_in_one_transaction(self):
        self.cursor.fetchone.return_value = (17,)

        with (
            patch(
                'models.Owner.approval_model.transaction.atomic',
                return_value=nullcontext(),
            ) as atomic,
            patch('models.Owner.approval_model.connection') as database,
        ):
            database.cursor.return_value = self.cursor_context
            resolve_approval(
                request_id=17,
                owner_staff_id=3,
                user_id=8,
                approved=True,
                resolution_note='Đã kiểm tra',
                ip_address='127.0.0.1',
            )

        atomic.assert_called_once()
        statements = [call.args[0] for call in self.cursor.execute.call_args_list]
        self.assertIn('SELECT fn_resolve_approval', statements[1])
        self.assertIn('INSERT INTO audit_logs', statements[2])
        self.assertIn('approval.approved', self.cursor.execute.call_args_list[2].args[1])

    def test_cannot_resolve_an_already_processed_request(self):
        self.cursor.fetchone.return_value = None

        with (
            patch(
                'models.Owner.approval_model.transaction.atomic',
                return_value=nullcontext(),
            ),
            patch('models.Owner.approval_model.connection') as database,
        ):
            database.cursor.return_value = self.cursor_context
            with self.assertRaises(ApprovalNotPendingError):
                resolve_approval(
                    request_id=17,
                    owner_staff_id=3,
                    user_id=8,
                    approved=False,
                    resolution_note='',
                    ip_address='127.0.0.1',
                )

        self.cursor.execute.assert_called_once()


@override_settings(ALLOWED_HOSTS=['testserver'])
class OwnerAccountCreationPageTests(SimpleTestCase):
    def make_request(self, user_id, role_id):
        from django.contrib.auth.models import AnonymousUser
        from django.test import RequestFactory

        request = RequestFactory().get('/accounts/create/')
        request.session = SimpleNamespace(
            get=lambda key, default=None: {
                'user_id': user_id,
                'role_id': role_id,
            }.get(key, default),
            set_expiry=MagicMock(),
        )
        request._messages = []
        request.user = AnonymousUser()
        return request

    @patch('controllers.login.login.auth_decorators.get_current_account')
    def test_owner_can_open_account_creation_from_owner_workspace(
        self,
        get_current_account_mock,
    ):
        get_current_account_mock.return_value = {
            'user_id': 1,
            'staff_id': 2,
            'role_id': 3,
            'role_name': 'Owner',
            'full_name': 'Shop Owner',
        }

        from controllers.login.createAccount.create_account_controller import (
            account_create_view,
        )

        response = account_create_view(self.make_request(1, 3))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Tạo tài khoản nhân viên')
        self.assertContains(response, 'Tài khoản nhân viên')
        self.assertContains(response, '<option value="Owner">Chủ cửa hàng</option>', html=True)

    @patch('controllers.login.login.auth_decorators.get_current_account')
    def test_manager_can_create_accounts_but_cannot_assign_owner(
        self,
        get_current_account_mock,
    ):
        get_current_account_mock.return_value = {
            'user_id': 4,
            'staff_id': 5,
            'role_id': 6,
            'role_name': 'Manager',
            'full_name': 'Shop Manager',
        }

        from controllers.login.createAccount.create_account_controller import (
            account_create_view,
        )

        response = account_create_view(self.make_request(4, 6))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Tạo tài khoản')
        self.assertNotContains(response, '<option value="Owner">', html=False)
