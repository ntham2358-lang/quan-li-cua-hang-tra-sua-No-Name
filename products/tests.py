import json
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


@override_settings(
    ALLOWED_HOSTS=['testserver'],
    SESSION_ENGINE='django.contrib.sessions.backends.signed_cookies',
)
class LoginPageTests(SimpleTestCase):
    def test_login_form_is_served(self):
        response = self.client.get('/login/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Đăng nhập')

    def test_logout_requires_post_and_redirects_to_login(self):
        self.assertEqual(self.client.get('/logout/').status_code, 405)

        response = self.client.post('/logout/')

        self.assertRedirects(
            response,
            '/login/',
            fetch_redirect_response=False,
        )

    @patch('controllers.login.login.auth_decorators.get_current_account')
    def test_order_workspace_redirects_to_order_pos(
        self,
        get_current_account_mock,
    ):
        from django.conf import settings

        get_current_account_mock.return_value = {
            'user_id': 1,
            'staff_id': 2,
            'role_id': 3,
            'role_name': 'Order',
            'full_name': 'Order Staff',
        }
        session = self.client.session
        session['user_id'] = 1
        session['role_id'] = 3
        session.save()
        self.client.cookies[settings.SESSION_COOKIE_NAME] = session.session_key

        response = self.client.get('/workspaces/order-pos/')

        self.assertRedirects(
            response,
            '/order/',
            fetch_redirect_response=False,
        )

    @patch('controllers.login.login.auth_decorators.get_current_account')
    def test_barista_workspace_redirects_to_kds(self, get_current_account_mock):
        from django.conf import settings

        get_current_account_mock.return_value = {
            'user_id': 1,
            'staff_id': 2,
            'role_id': 4,
            'role_name': 'Barista',
            'full_name': 'Barista Staff',
        }
        session = self.client.session
        session['user_id'] = 1
        session['role_id'] = 4
        session.save()
        self.client.cookies[settings.SESSION_COOKIE_NAME] = session.session_key

        response = self.client.get('/workspaces/barista-kds/')

        self.assertRedirects(
            response,
            '/barista/',
            fetch_redirect_response=False,
        )


class ManagerStockVoucherTemplateTests(SimpleTestCase):
    def test_stock_voucher_detail_template_compiles(self):
        from django.template.loader import get_template

        get_template('Manager/stock_voucher_detail.html')


@override_settings(
    ALLOWED_HOSTS=['testserver'],
    SESSION_ENGINE='django.contrib.sessions.backends.signed_cookies',
)
class BaristaKDSViewsTests(SimpleTestCase):
    def set_barista_session(self, role_id=4):
        from django.conf import settings

        session = self.client.session
        session['user_id'] = 1
        session['role_id'] = role_id
        session.save()
        self.client.cookies[settings.SESSION_COOKIE_NAME] = session.session_key

    @patch('controllers.login.login.auth_decorators.get_current_account')
    @patch('controllers.Barista.barista_controller.get_kds_orders')
    def test_barista_can_open_kds(
        self,
        get_kds_orders_mock,
        get_current_account_mock,
    ):
        get_current_account_mock.return_value = {
            'user_id': 1,
            'staff_id': 2,
            'role_id': 4,
            'role_name': 'Barista',
            'full_name': 'Barista Staff',
        }
        get_kds_orders_mock.return_value = []
        self.set_barista_session()

        response = self.client.get('/barista/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'KDS · PHA CHẾ')
        get_kds_orders_mock.assert_called_once_with('all')

    @patch('controllers.login.login.auth_decorators.get_current_account')
    def test_non_barista_cannot_open_kds(self, get_current_account_mock):
        get_current_account_mock.return_value = {
            'user_id': 1,
            'staff_id': 2,
            'role_id': 3,
            'role_name': 'Order',
            'full_name': 'Order Staff',
        }
        self.set_barista_session(role_id=3)

        response = self.client.get('/barista/')

        self.assertEqual(response.status_code, 403)

    @patch('controllers.login.login.auth_decorators.get_current_account')
    @patch('controllers.Barista.barista_controller.update_kds_order_status')
    def test_barista_can_start_an_order(
        self,
        update_status_mock,
        get_current_account_mock,
    ):
        get_current_account_mock.return_value = {
            'user_id': 1,
            'staff_id': 2,
            'role_id': 4,
            'role_name': 'Barista',
            'full_name': 'Barista Staff',
        }
        update_status_mock.return_value = True
        self.set_barista_session()

        response = self.client.post(
            '/barista/orders/42/status/',
            {'state': 'making'},
        )

        self.assertRedirects(
            response,
            '/barista/',
            fetch_redirect_response=False,
        )
        update_status_mock.assert_called_once_with(
            42,
            'Đã thanh toán',
            'Đang pha chế',
        )


class BaristaKDSModelTests(SimpleTestCase):
    def test_orders_are_sorted_newest_first_and_items_keep_stable_order(self):
        from models.Bartender.kds_model import get_kds_orders

        cursor = MagicMock()
        cursor.fetchall.return_value = []
        cursor_context = MagicMock()
        cursor_context.__enter__.return_value = cursor

        with patch('models.Bartender.kds_model.connection') as database:
            database.cursor.return_value = cursor_context
            self.assertEqual(get_kds_orders(), [])

        query = cursor.execute.call_args.args[0]
        self.assertIn(
            'ORDER BY o.created_at DESC, o.order_id DESC, '
            'od.order_detail_id ASC, odt.id ASC',
            query,
        )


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


class OrderReadyNotificationTests(SimpleTestCase):
    def test_completed_orders_are_returned_for_order_pos_notification(self):
        from models.Order.order_pos_model import list_ready_orders_today

        cursor = MagicMock()
        cursor.fetchall.side_effect = [
            [(42, 'Ít đá', '16:00')],
            [(42, 2, 'Trà sữa truyền thống', 'M')],
        ]
        cursor_context = MagicMock()
        cursor_context.__enter__.return_value = cursor

        with patch('models.Order.order_pos_model.connection') as database:
            database.cursor.return_value = cursor_context
            ready_orders = list_ready_orders_today()

        self.assertEqual(
            ready_orders,
            [{
                'order_id': 42,
                'order_code': '#00042',
                'order_note': 'Ít đá',
                'created_time': '16:00',
                'summary': '2x Trà sữa truyền thống (Size M)',
            }],
        )
        self.assertEqual(cursor.execute.call_count, 2)

    @patch('controllers.login.login.auth_decorators.get_current_account')
    @patch(
        'controllers.Order.order_controller.list_ready_orders_today',
        return_value=[],
    )
    def test_order_notification_endpoint_returns_ready_orders(
        self,
        ready_orders_mock,
        get_current_account_mock,
    ):
        from django.test import RequestFactory
        from controllers.Order.order_controller import (
            order_ready_notifications_api,
        )

        get_current_account_mock.return_value = {
            'user_id': 1,
            'staff_id': 2,
            'role_id': 3,
            'role_name': 'Order',
            'full_name': 'Order Staff',
        }
        request = RequestFactory().get(
            '/order/api/ready-orders/',
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        request.session = SimpleNamespace(
            get=lambda key, default=None: {
                'user_id': 1,
                'role_id': 3,
            }.get(key, default),
            set_expiry=MagicMock(),
        )

        response = order_ready_notifications_api(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            json.loads(response.content),
            {'ok': True, 'ready_orders': [], 'count': 0},
        )
        ready_orders_mock.assert_called_once()


class CashierFormTests(SimpleTestCase):
    def test_payment_form_requires_cash_received_for_cash_method(self):
        from controllers.Cashier.cashier_forms import PaymentConfirmForm

        form = PaymentConfirmForm({'payment_method': 'Tiền mặt'})
        self.assertFalse(form.is_valid())
        self.assertIn('cash_received', form.errors)

    def test_payment_form_allows_qr_without_cash_received(self):
        from controllers.Cashier.cashier_forms import PaymentConfirmForm

        form = PaymentConfirmForm({
            'payment_method': 'Chuyển khoản QR',
            'transaction_ref': 'FT261213001',
        })
        self.assertTrue(form.is_valid())
        self.assertIsNone(form.cleaned_data['cash_received'])
        self.assertEqual(form.cleaned_data['transaction_ref'], 'FT261213001')

    def test_promotion_form_normalizes_uppercase(self):
        from controllers.Cashier.cashier_forms import PromotionApplyForm

        form = PromotionApplyForm({'promo_code': '  welcome10 '})
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data['promo_code'], 'WELCOME10')

    def test_history_filter_rejects_reversed_dates(self):
        from controllers.Cashier.cashier_forms import PaymentHistoryFilterForm

        form = PaymentHistoryFilterForm({
            'start_date': '2026-12-15',
            'end_date': '2026-12-10',
            'payment_method': '',
            'keyword': '',
        })
        self.assertFalse(form.is_valid())
        self.assertIn('end_date', form.errors)


class CashierModelTests(SimpleTestCase):
    def make_cursor(self, fetchone_values):
        cursor = MagicMock()
        cursor.fetchone.side_effect = list(fetchone_values)
        cursor_context = MagicMock()
        cursor_context.__enter__.return_value = cursor
        return cursor, cursor_context

    def test_complete_payment_rejects_insufficient_cash_before_pg_call(self):
        from decimal import Decimal
        from models.Cashier.cashier_order_model import (
            CashierValidationError,
            complete_order_payment,
        )

        cursor, cursor_context = self.make_cursor([
            (12, 'Chờ thanh toán', Decimal('50000'), Decimal('0'), Decimal('50000'), None, None),
        ])
        cursor.description = [
            SimpleNamespace(name=col)
            for col in (
                'order_id',
                'order_status',
                'subtotal_amount',
                'discount_amount',
                'total_amount',
                'promotion_id',
                'customer_id',
            )
        ]

        with (
            patch(
                'models.Cashier.cashier_order_model.transaction.atomic',
                return_value=nullcontext(),
            ),
            patch('models.Cashier.cashier_order_model.connection') as database,
        ):
            database.cursor.return_value = cursor_context
            with self.assertRaises(CashierValidationError):
                complete_order_payment(
                    order_id=12,
                    payment_method='Tiền mặt',
                    cash_received=Decimal('40000'),
                    transaction_ref=None,
                    user_id=9,
                    cashier_staff_id=11,
                    ip_address='127.0.0.1',
                )

        cursor.execute.assert_called_once()

    def test_complete_payment_calls_pg_function_and_writes_audit_log(self):
        from decimal import Decimal
        from models.Cashier.cashier_order_model import complete_order_payment

        cursor, cursor_context = self.make_cursor([
            (12, 'Chờ thanh toán', Decimal('50000'), Decimal('5000'), Decimal('45000'), 2, None),
            (88,),
        ])
        cursor.description = [
            SimpleNamespace(name=col)
            for col in (
                'order_id',
                'order_status',
                'subtotal_amount',
                'discount_amount',
                'total_amount',
                'promotion_id',
                'customer_id',
            )
        ]

        with (
            patch(
                'models.Cashier.cashier_order_model.transaction.atomic',
                return_value=nullcontext(),
            ),
            patch('models.Cashier.cashier_order_model.connection') as database,
        ):
            database.cursor.return_value = cursor_context
            payment_id = complete_order_payment(
                order_id=12,
                payment_method='Tiền mặt',
                cash_received=Decimal('50000'),
                transaction_ref=None,
                user_id=9,
                cashier_staff_id=11,
                ip_address='127.0.0.1',
            )

        self.assertEqual(payment_id, 88)
        self.assertEqual(cursor.execute.call_count, 3)
        self.assertIn('fn_complete_order_payment', cursor.execute.call_args_list[1].args[0])
        self.assertIn('INSERT INTO audit_logs', cursor.execute.call_args_list[2].args[0])

    def test_apply_promotion_maps_pg_exception_to_validation_error(self):
        from decimal import Decimal
        from models.Cashier.cashier_order_model import (
            CashierValidationError,
            apply_promotion,
        )

        cursor = MagicMock()
        cursor.description = [
            SimpleNamespace(name=col)
            for col in (
                'order_id',
                'order_status',
                'promotion_id',
                'subtotal_amount',
                'discount_amount',
                'total_amount',
                'points_redeemed',
            )
        ]
        cursor.fetchone.return_value = (
            12,
            'Chờ thanh toán',
            None,
            Decimal('30000'),
            Decimal('0'),
            Decimal('30000'),
            0,
        )
        cursor.execute.side_effect = [
            None,
            DatabaseError('ERROR: Mã khuyến mãi không hợp lệ/hết hạn\nCONTEXT: PL/pgSQL'),
        ]
        cursor_context = MagicMock()
        cursor_context.__enter__.return_value = cursor

        with (
            patch(
                'models.Cashier.cashier_order_model.transaction.atomic',
                return_value=nullcontext(),
            ),
            patch('models.Cashier.cashier_order_model.connection') as database,
        ):
            database.cursor.return_value = cursor_context
            with self.assertRaises(CashierValidationError) as ctx:
                apply_promotion(
                    order_id=12,
                    promo_code='EXPIRED',
                    user_id=9,
                    ip_address='127.0.0.1',
                )

        self.assertIn('Mã khuyến mãi không hợp lệ/hết hạn', ctx.exception.message)


@override_settings(ALLOWED_HOSTS=['testserver'])
class CashierViewsTests(SimpleTestCase):
    def make_request(self, path, method='GET', data=None, user_id=9, role_id=4):
        from django.contrib.auth.models import AnonymousUser
        from django.contrib.messages.storage.fallback import FallbackStorage
        from django.test import RequestFactory

        factory = RequestFactory()
        request = factory.post(path, data or {}) if method == 'POST' else factory.get(path, data or {})
        request.session = SimpleNamespace(
            get=lambda key, default=None: {
                'user_id': user_id,
                'role_id': role_id,
            }.get(key, default),
            set_expiry=MagicMock(),
        )
        request._messages = FallbackStorage(request)
        request.user = AnonymousUser()
        return request

    def sample_summary(self):
        from decimal import Decimal

        return {
            'pending_count': 1,
            'pending_total': Decimal('45000'),
            'today_paid_count': 2,
            'today_revenue': Decimal('95000'),
            'today_cash': Decimal('55000'),
            'today_qr': Decimal('40000'),
        }

    def sample_order_detail(self, paid=False):
        from datetime import datetime, timezone
        from decimal import Decimal

        return {
            'order_id': 15,
            'staff_id': 6,
            'customer_id': None,
            'promotion_id': 1,
            'created_at': datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc),
            'subtotal_amount': Decimal('50000'),
            'discount_amount': Decimal('5000'),
            'points_redeemed': 0,
            'total_amount': Decimal('45000'),
            'order_status': 'Đã thanh toán' if paid else 'Chờ thanh toán',
            'note': 'Ít đá',
            'order_staff_name': 'Thanh Truc',
            'customer_name': None,
            'customer_phone': None,
            'customer_points': None,
            'promo_code': 'GIAM5K',
            'promo_name': 'Giảm 5K',
            'promo_discount_type': 'FIXED',
            'promo_discount_value': Decimal('5000'),
            'payment_id': 42 if paid else None,
            'payment_method': 'Tiền mặt' if paid else None,
            'amount_paid': Decimal('45000') if paid else None,
            'cash_received': Decimal('50000') if paid else None,
            'change_amount': Decimal('5000') if paid else Decimal('0'),
            'paid_at': datetime(2026, 12, 13, 9, 5, tzinfo=timezone.utc) if paid else None,
            'transaction_ref': None,
            'payment_status': 'SUCCESS' if paid else None,
            'total_cups': 1,
            'items': [
                {
                    'order_detail_id': 101,
                    'product_id': 1,
                    'size_id': 2,
                    'product_name_snapshot': 'Trà sữa truyền thống',
                    'base_price_snapshot': Decimal('35000'),
                    'size_name_snapshot': 'M',
                    'size_price_snapshot': Decimal('5000'),
                    'sugar_level': '50%',
                    'ice_level': '70%',
                    'quantity': 1,
                    'item_note': '',
                    'line_total': Decimal('50000'),
                    'unit_price': Decimal('50000'),
                    'toppings': [
                        {
                            'order_detail_id': 101,
                            'topping_id': 1,
                            'topping_name_snapshot': 'Trân châu đen',
                            'quantity': 1,
                            'price_snapshot': Decimal('10000'),
                        }
                    ],
                }
            ],
        }

    @patch('controllers.login.login.auth_decorators.get_current_account')
    def test_non_cashier_gets_403_on_cashier_pos(self, get_current_account_mock):
        from controllers.Cashier.cashier_controller import cashier_pos

        get_current_account_mock.return_value = {
            'user_id': 7,
            'staff_id': 9,
            'role_id': 5,
            'role_name': 'Barista',
            'full_name': 'Le van truong',
        }

        response = cashier_pos(self.make_request('/cashier/', user_id=7, role_id=5))
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Nhân viên thu ngân', status_code=403)

    @patch('controllers.Cashier.cashier_controller.list_active_promotions', return_value=[])
    @patch('controllers.Cashier.cashier_controller.get_order_detail')
    @patch('controllers.Cashier.cashier_controller.list_orders')
    @patch('controllers.Cashier.cashier_controller.get_cashier_summary')
    @patch('controllers.login.login.auth_decorators.get_current_account')
    def test_cashier_pos_renders_order_detail_and_payment_panel(
        self,
        get_current_account_mock,
        summary_mock,
        list_orders_mock,
        detail_mock,
        promos_mock,
    ):
        from datetime import datetime, timezone
        from decimal import Decimal
        from controllers.Cashier.cashier_controller import cashier_pos

        get_current_account_mock.return_value = {
            'user_id': 9,
            'staff_id': 11,
            'role_id': 4,
            'role_name': 'Cashier',
            'full_name': 'hoai',
        }
        summary_mock.return_value = self.sample_summary()
        list_orders_mock.return_value = [
            {
                'order_id': 15,
                'created_at': datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc),
                'subtotal_amount': Decimal('50000'),
                'discount_amount': Decimal('5000'),
                'points_redeemed': 0,
                'total_amount': Decimal('45000'),
                'order_status': 'Chờ thanh toán',
                'note': 'Ít đá',
                'promotion_id': 1,
                'customer_id': None,
                'order_staff_name': 'Thanh Truc',
                'customer_name': None,
                'customer_phone': None,
                'promo_code': 'GIAM5K',
                'payment_id': None,
                'payment_method': None,
                'paid_at': None,
                'payment_status': None,
                'total_cups': 1,
                'line_count': 1,
            }
        ]
        detail_mock.return_value = self.sample_order_detail(paid=False)

        response = cashier_pos(self.make_request('/cashier/'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Trà sữa truyền thống')
        self.assertContains(response, 'Trân châu đen')
        self.assertContains(response, 'GIAM5K')
        self.assertContains(response, '45.000 ₫')
        self.assertContains(response, 'Xác nhận thanh toán')

    @patch('controllers.Cashier.cashier_controller.get_order_detail')
    @patch('controllers.Cashier.cashier_controller.get_cashier_summary')
    @patch('controllers.login.login.auth_decorators.get_current_account')
    def test_cashier_receipt_renders_paid_invoice(
        self,
        get_current_account_mock,
        summary_mock,
        detail_mock,
    ):
        from controllers.Cashier.cashier_controller import cashier_receipt

        get_current_account_mock.return_value = {
            'user_id': 9,
            'staff_id': 11,
            'role_id': 4,
            'role_name': 'Cashier',
            'full_name': 'hoai',
        }
        summary_mock.return_value = self.sample_summary()
        detail_mock.return_value = self.sample_order_detail(paid=True)

        response = cashier_receipt(
            self.make_request('/cashier/orders/15/receipt/?paid=1'),
            order_id=15,
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'HD-000042')
        self.assertContains(response, 'HÓA ĐƠN BÁN HÀNG')
        self.assertContains(response, 'In hóa đơn')

    @patch('controllers.Cashier.cashier_controller.complete_order_payment', return_value=42)
    @patch('controllers.login.login.auth_decorators.get_current_account')
    def test_cashier_complete_payment_redirects_to_receipt(
        self,
        get_current_account_mock,
        pay_mock,
    ):
        from controllers.Cashier.cashier_controller import cashier_complete_payment

        get_current_account_mock.return_value = {
            'user_id': 9,
            'staff_id': 11,
            'role_id': 4,
            'role_name': 'Cashier',
            'full_name': 'hoai',
        }
        request = self.make_request(
            '/cashier/orders/15/pay/',
            method='POST',
            data={'payment_method': 'Tiền mặt', 'cash_received': '50000'},
        )
        response = cashier_complete_payment(request, order_id=15)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], '/cashier/orders/15/receipt/?paid=1')
        pay_mock.assert_called_once()
