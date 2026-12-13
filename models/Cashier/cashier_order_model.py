import json
from decimal import Decimal

from django.db import DatabaseError, connection, transaction


PAYMENT_METHOD_CASH = 'Tiền mặt'
PAYMENT_METHOD_QR = 'Chuyển khoản QR'
PAYMENT_METHODS = (
    (PAYMENT_METHOD_CASH, 'Tiền mặt'),
    (PAYMENT_METHOD_QR, 'Chuyển khoản QR'),
)

ORDER_STATUS_PENDING = 'Chờ thanh toán'
ORDER_STATUS_PAID = 'Đã thanh toán'
ORDER_STATUS_PREPARING = 'Đang pha chế'
ORDER_STATUS_DONE = 'Đã xong'
ORDER_STATUS_CANCELLED = 'Đã hủy'

PAID_ORDER_STATUSES = (
    ORDER_STATUS_PAID,
    ORDER_STATUS_PREPARING,
    ORDER_STATUS_DONE,
)


class CashierValidationError(Exception):
    def __init__(self, message, field_name=None):
        self.message = message
        self.field_name = field_name
        super().__init__(message)


class CashierNotFoundError(Exception):
    pass


def _row_as_dict(cursor):
    row = cursor.fetchone()
    if row is None:
        return None
    columns = [
        column.name if hasattr(column, 'name') else column[0]
        for column in cursor.description
    ]
    return dict(zip(columns, row))


def _rows_as_dicts(cursor):
    columns = [
        column.name if hasattr(column, 'name') else column[0]
        for column in cursor.description
    ]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def _extract_pg_error(error):
    raw = str(error).strip()
    if not raw:
        return 'Không thể thực hiện thao tác. Vui lòng thử lại.'
    first_line = raw.splitlines()[0].strip()
    if first_line.startswith('ERROR:'):
        first_line = first_line[len('ERROR:'):].strip()
    return first_line


def _write_audit_log(
    cursor,
    user_id,
    action,
    table_name,
    record_id,
    old_data=None,
    new_data=None,
    ip_address=None,
):
    cursor.execute(
        """
        INSERT INTO audit_logs
            (user_id, action, table_name, record_id,
             old_data, new_data, ip_address)
        VALUES (%s, %s, %s, %s, %s::jsonb, %s::jsonb, %s::inet)
        """,
        [
            user_id,
            action,
            table_name,
            record_id,
            json.dumps(old_data, default=str) if old_data is not None else None,
            json.dumps(new_data, default=str) if new_data is not None else None,
            ip_address or None,
        ],
    )


def get_cashier_summary():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*) AS pending_count,
                   COALESCE(SUM(total_amount), 0) AS pending_total
            FROM orders
            WHERE order_status = %s
            """,
            [ORDER_STATUS_PENDING],
        )
        pending = _row_as_dict(cursor)

        cursor.execute(
            """
            SELECT COUNT(*) AS today_paid_count,
                   COALESCE(SUM(p.amount_paid), 0) AS today_revenue,
                   COALESCE(SUM(CASE WHEN p.payment_method = %s
                                     THEN p.amount_paid ELSE 0 END), 0) AS today_cash,
                   COALESCE(SUM(CASE WHEN p.payment_method = %s
                                     THEN p.amount_paid ELSE 0 END), 0) AS today_qr
            FROM payments p
            JOIN orders o ON o.order_id = p.order_id
            WHERE p.payment_status = 'SUCCESS'
              AND o.order_status <> %s
              AND DATE(p.paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
                  = (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            """,
            [PAYMENT_METHOD_CASH, PAYMENT_METHOD_QR, ORDER_STATUS_CANCELLED],
        )
        today = _row_as_dict(cursor)

    return {
        'pending_count': pending['pending_count'],
        'pending_total': pending['pending_total'],
        'today_paid_count': today['today_paid_count'],
        'today_revenue': today['today_revenue'],
        'today_cash': today['today_cash'],
        'today_qr': today['today_qr'],
    }


def list_orders(status_filter='pending', keyword=None, limit=100):
    clauses = []
    params = []

    if status_filter == 'pending':
        clauses.append('o.order_status = %s')
        params.append(ORDER_STATUS_PENDING)
    elif status_filter == 'paid_today':
        clauses.append('o.order_status IN (%s, %s, %s)')
        params.extend(PAID_ORDER_STATUSES)
        clauses.append(
            "DATE(COALESCE(p.paid_at, o.created_at) AT TIME ZONE 'Asia/Ho_Chi_Minh')"
            " = (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh')::date"
        )
    elif status_filter == 'paid':
        clauses.append('o.order_status IN (%s, %s, %s)')
        params.extend(PAID_ORDER_STATUSES)
    elif status_filter == 'cancelled':
        clauses.append('o.order_status = %s')
        params.append(ORDER_STATUS_CANCELLED)

    if keyword:
        cleaned = keyword.strip().lstrip('#')
        like = f'%{cleaned}%'
        clauses.append(
            """(
                CAST(o.order_id AS TEXT) ILIKE %s
                OR COALESCE(c.full_name, '') ILIKE %s
                OR COALESCE(c.phone, '') ILIKE %s
                OR s.full_name ILIKE %s
                OR COALESCE(pr.promo_code, '') ILIKE %s
            )"""
        )
        params.extend([like, like, like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ''
    order_by = (
        'o.created_at ASC, o.order_id ASC'
        if status_filter == 'pending'
        else 'COALESCE(p.paid_at, o.created_at) DESC, o.order_id DESC'
    )

    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT o.order_id,
                   o.created_at,
                   o.subtotal_amount,
                   o.discount_amount,
                   o.points_redeemed,
                   o.total_amount,
                   o.order_status,
                   o.note,
                   o.promotion_id,
                   o.customer_id,
                   s.full_name AS order_staff_name,
                   c.full_name AS customer_name,
                   c.phone AS customer_phone,
                   pr.promo_code,
                   p.payment_id,
                   p.payment_method,
                   p.paid_at,
                   p.payment_status,
                   COALESCE(item_agg.total_cups, 0) AS total_cups,
                   COALESCE(item_agg.line_count, 0) AS line_count
            FROM orders o
            JOIN staff s ON s.staff_id = o.staff_id
            LEFT JOIN customers c ON c.customer_id = o.customer_id
            LEFT JOIN promotions pr ON pr.promotion_id = o.promotion_id
            LEFT JOIN payments p ON p.order_id = o.order_id
            LEFT JOIN (
                SELECT order_id,
                       SUM(quantity) AS total_cups,
                       COUNT(*) AS line_count
                FROM order_details
                GROUP BY order_id
            ) item_agg ON item_agg.order_id = o.order_id
            {where_sql}
            ORDER BY {order_by}
            LIMIT %s
            """,
            [*params, limit],
        )
        return _rows_as_dicts(cursor)


def get_order_detail(order_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT o.order_id,
                   o.staff_id,
                   o.customer_id,
                   o.promotion_id,
                   o.created_at,
                   o.subtotal_amount,
                   o.discount_amount,
                   o.points_redeemed,
                   o.total_amount,
                   o.order_status,
                   o.note,
                   s.full_name AS order_staff_name,
                   c.full_name AS customer_name,
                   c.phone AS customer_phone,
                   c.points AS customer_points,
                   pr.promo_code,
                   pr.promo_name,
                   pr.discount_type AS promo_discount_type,
                   pr.discount_value AS promo_discount_value,
                   p.payment_id,
                   p.payment_method,
                   p.amount_paid,
                   p.cash_received,
                   p.change_amount,
                   p.paid_at,
                   p.transaction_ref,
                   p.payment_status
            FROM orders o
            JOIN staff s ON s.staff_id = o.staff_id
            LEFT JOIN customers c ON c.customer_id = o.customer_id
            LEFT JOIN promotions pr ON pr.promotion_id = o.promotion_id
            LEFT JOIN payments p ON p.order_id = o.order_id
            WHERE o.order_id = %s
            """,
            [order_id],
        )
        order = _row_as_dict(cursor)
        if order is None:
            raise CashierNotFoundError()

        cursor.execute(
            """
            SELECT od.order_detail_id,
                   od.product_id,
                   od.size_id,
                   od.product_name_snapshot,
                   od.base_price_snapshot,
                   od.size_name_snapshot,
                   od.size_price_snapshot,
                   od.sugar_level,
                   od.ice_level,
                   od.quantity,
                   od.item_note,
                   od.line_total
            FROM order_details od
            WHERE od.order_id = %s
            ORDER BY od.order_detail_id ASC
            """,
            [order_id],
        )
        items = _rows_as_dicts(cursor)

        toppings_by_detail = {}
        if items:
            detail_ids = [item['order_detail_id'] for item in items]
            cursor.execute(
                """
                SELECT odt.order_detail_id,
                       odt.topping_id,
                       odt.topping_name_snapshot,
                       odt.quantity,
                       odt.price_snapshot
                FROM order_detail_toppings odt
                WHERE odt.order_detail_id = ANY(%s)
                ORDER BY odt.id ASC
                """,
                [detail_ids],
            )
            for topping in _rows_as_dicts(cursor):
                toppings_by_detail.setdefault(
                    topping['order_detail_id'], []
                ).append(topping)

        for item in items:
            item_toppings = toppings_by_detail.get(item['order_detail_id'], [])
            topping_unit_total = sum(
                (t['price_snapshot'] * t['quantity'] for t in item_toppings),
                Decimal('0'),
            )
            item['toppings'] = item_toppings
            item['unit_price'] = (
                item['base_price_snapshot']
                + item['size_price_snapshot']
                + topping_unit_total
            )

        order['items'] = items
        order['total_cups'] = sum(item['quantity'] for item in items)
        return order


def list_active_promotions(subtotal=None):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT promotion_id,
                   promo_code,
                   promo_name,
                   min_order_value,
                   discount_type,
                   discount_value,
                   max_discount,
                   start_date,
                   end_date,
                   usage_limit,
                   used_count
            FROM promotions
            WHERE is_active = TRUE
              AND CURRENT_DATE BETWEEN start_date AND end_date
              AND (usage_limit IS NULL OR used_count < usage_limit)
            ORDER BY min_order_value ASC, promotion_id DESC
            """
        )
        promotions = _rows_as_dicts(cursor)

    subtotal_dec = Decimal(str(subtotal or 0))
    for promo in promotions:
        eligible = subtotal_dec >= promo['min_order_value']
        promo['is_eligible'] = eligible
        if promo['discount_type'] == 'PERCENT':
            estimated = subtotal_dec * promo['discount_value'] / Decimal('100')
            if promo['max_discount'] is not None:
                estimated = min(estimated, promo['max_discount'])
        else:
            estimated = promo['discount_value']
        promo['estimated_discount'] = min(estimated, subtotal_dec)
        promo['shortfall'] = max(promo['min_order_value'] - subtotal_dec, Decimal('0'))

    return promotions


def apply_promotion(order_id, promo_code, user_id, ip_address=None):
    normalized_code = (promo_code or '').strip().upper()
    if not normalized_code:
        raise CashierValidationError('Vui lòng nhập mã khuyến mãi.', 'promo_code')

    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT order_id, order_status, promotion_id,
                           subtotal_amount, discount_amount, total_amount,
                           points_redeemed
                    FROM orders
                    WHERE order_id = %s
                    FOR UPDATE
                    """,
                    [order_id],
                )
                order = _row_as_dict(cursor)
                if order is None:
                    raise CashierNotFoundError()
                if order['order_status'] != ORDER_STATUS_PENDING:
                    raise CashierValidationError(
                        'Chỉ có thể áp dụng khuyến mãi cho đơn đang chờ thanh toán.'
                    )
                if order['points_redeemed'] > 0:
                    raise CashierValidationError(
                        'Đơn hàng đã đổi điểm thành viên, không thể ghi đè mã khuyến mãi.'
                    )

                old_data = {
                    'promotion_id': order['promotion_id'],
                    'discount_amount': str(order['discount_amount']),
                    'total_amount': str(order['total_amount']),
                }

                cursor.execute(
                    'SELECT fn_apply_promotion(%s, %s)',
                    [order_id, normalized_code],
                )
                discount_amount = cursor.fetchone()[0]

                cursor.execute(
                    """
                    SELECT promotion_id, discount_amount, total_amount
                    FROM orders
                    WHERE order_id = %s
                    """,
                    [order_id],
                )
                updated = _row_as_dict(cursor)
                _write_audit_log(
                    cursor=cursor,
                    user_id=user_id,
                    action='cashier.promotion.apply',
                    table_name='orders',
                    record_id=order_id,
                    old_data=old_data,
                    new_data={
                        'promo_code': normalized_code,
                        'promotion_id': updated['promotion_id'],
                        'discount_amount': str(updated['discount_amount']),
                        'total_amount': str(updated['total_amount']),
                    },
                    ip_address=ip_address,
                )
                return discount_amount
    except (CashierNotFoundError, CashierValidationError):
        raise
    except DatabaseError as error:
        raise CashierValidationError(_extract_pg_error(error), 'promo_code') from error


def remove_promotion(order_id, user_id, ip_address=None):
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT order_id, order_status, promotion_id,
                       subtotal_amount, discount_amount, total_amount,
                       points_redeemed
                FROM orders
                WHERE order_id = %s
                FOR UPDATE
                """,
                [order_id],
            )
            order = _row_as_dict(cursor)
            if order is None:
                raise CashierNotFoundError()
            if order['order_status'] != ORDER_STATUS_PENDING:
                raise CashierValidationError(
                    'Chỉ có thể gỡ khuyến mãi cho đơn đang chờ thanh toán.'
                )
            if order['promotion_id'] is None:
                raise CashierValidationError('Đơn hàng hiện chưa áp dụng mã khuyến mãi.')
            if order['points_redeemed'] > 0:
                raise CashierValidationError(
                    'Đơn hàng có áp dụng đổi điểm, không thể tự động gỡ khuyến mãi.'
                )

            old_data = {
                'promotion_id': order['promotion_id'],
                'discount_amount': str(order['discount_amount']),
                'total_amount': str(order['total_amount']),
            }

            cursor.execute(
                """
                UPDATE orders
                SET promotion_id = NULL,
                    discount_amount = 0,
                    total_amount = subtotal_amount
                WHERE order_id = %s
                """,
                [order_id],
            )
            _write_audit_log(
                cursor=cursor,
                user_id=user_id,
                action='cashier.promotion.remove',
                table_name='orders',
                record_id=order_id,
                old_data=old_data,
                new_data={
                    'promotion_id': None,
                    'discount_amount': '0',
                    'total_amount': str(order['subtotal_amount']),
                },
                ip_address=ip_address,
            )


def attach_customer_by_phone(order_id, phone, user_id, ip_address=None):
    cleaned_phone = (phone or '').strip()
    if not cleaned_phone:
        raise CashierValidationError('Vui lòng nhập số điện thoại khách hàng.', 'phone')

    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT order_id, order_status, customer_id
                FROM orders
                WHERE order_id = %s
                FOR UPDATE
                """,
                [order_id],
            )
            order = _row_as_dict(cursor)
            if order is None:
                raise CashierNotFoundError()
            if order['order_status'] != ORDER_STATUS_PENDING:
                raise CashierValidationError(
                    'Chỉ có thể gắn khách hàng cho đơn đang chờ thanh toán.'
                )

            cursor.execute(
                """
                SELECT customer_id, full_name, phone, points
                FROM customers
                WHERE phone = %s
                """,
                [cleaned_phone],
            )
            customer = _row_as_dict(cursor)
            if customer is None:
                raise CashierValidationError(
                    f'Không tìm thấy khách hàng thành viên với SĐT {cleaned_phone}.',
                    'phone',
                )

            cursor.execute(
                """
                UPDATE orders
                SET customer_id = %s
                WHERE order_id = %s
                """,
                [customer['customer_id'], order_id],
            )
            _write_audit_log(
                cursor=cursor,
                user_id=user_id,
                action='cashier.customer.attach',
                table_name='orders',
                record_id=order_id,
                old_data={'customer_id': order['customer_id']},
                new_data={
                    'customer_id': customer['customer_id'],
                    'phone': customer['phone'],
                },
                ip_address=ip_address,
            )
            return customer


def detach_customer_from_order(order_id, user_id, ip_address=None):
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT order_id, order_status, customer_id, points_redeemed
                FROM orders
                WHERE order_id = %s
                FOR UPDATE
                """,
                [order_id],
            )
            order = _row_as_dict(cursor)
            if order is None:
                raise CashierNotFoundError()
            if order['order_status'] != ORDER_STATUS_PENDING:
                raise CashierValidationError(
                    'Chỉ có thể gỡ khách hàng khỏi đơn đang chờ thanh toán.'
                )
            if order['points_redeemed'] > 0:
                raise CashierValidationError(
                    'Không thể gỡ khách hàng khi đơn đã đổi điểm thành viên.'
                )

            cursor.execute(
                'UPDATE orders SET customer_id = NULL WHERE order_id = %s',
                [order_id],
            )
            _write_audit_log(
                cursor=cursor,
                user_id=user_id,
                action='cashier.customer.detach',
                table_name='orders',
                record_id=order_id,
                old_data={'customer_id': order['customer_id']},
                new_data={'customer_id': None},
                ip_address=ip_address,
            )


def complete_order_payment(
    order_id,
    payment_method,
    cash_received,
    transaction_ref,
    user_id,
    cashier_staff_id,
    ip_address=None,
):
    if payment_method not in (PAYMENT_METHOD_CASH, PAYMENT_METHOD_QR):
        raise CashierValidationError(
            'Phương thức thanh toán không hợp lệ.', 'payment_method'
        )

    cleaned_ref = (transaction_ref or '').strip() or None

    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT order_id, order_status, subtotal_amount,
                           discount_amount, total_amount, promotion_id, customer_id
                    FROM orders
                    WHERE order_id = %s
                    FOR UPDATE
                    """,
                    [order_id],
                )
                order = _row_as_dict(cursor)
                if order is None:
                    raise CashierNotFoundError()
                if order['order_status'] != ORDER_STATUS_PENDING:
                    raise CashierValidationError(
                        'Đơn hàng không còn ở trạng thái Chờ thanh toán.'
                    )

                total_amount = order['total_amount']
                if payment_method == PAYMENT_METHOD_CASH:
                    if cash_received is None:
                        raise CashierValidationError(
                            'Vui lòng nhập số tiền khách đưa.', 'cash_received'
                        )
                    amount_submitted = Decimal(str(cash_received))
                    if amount_submitted < total_amount:
                        raise CashierValidationError(
                            'Số tiền khách đưa nhỏ hơn tổng tiền cần thanh toán.',
                            'cash_received',
                        )
                else:
                    amount_submitted = total_amount

                cursor.execute(
                    'SELECT fn_complete_order_payment(%s, %s, %s, %s, %s)',
                    [
                        order_id,
                        payment_method,
                        amount_submitted,
                        0,
                        cleaned_ref,
                    ],
                )
                payment_id = cursor.fetchone()[0]

                change_amount = (
                    amount_submitted - total_amount
                    if payment_method == PAYMENT_METHOD_CASH
                    else Decimal('0')
                )

                _write_audit_log(
                    cursor=cursor,
                    user_id=user_id,
                    action='cashier.payment.complete',
                    table_name='payments',
                    record_id=payment_id,
                    old_data={'order_status': ORDER_STATUS_PENDING},
                    new_data={
                        'order_id': order_id,
                        'payment_id': payment_id,
                        'payment_method': payment_method,
                        'amount_paid': str(total_amount),
                        'cash_received': (
                            str(amount_submitted)
                            if payment_method == PAYMENT_METHOD_CASH
                            else None
                        ),
                        'change_amount': str(change_amount),
                        'transaction_ref': cleaned_ref,
                        'cashier_staff_id': cashier_staff_id,
                    },
                    ip_address=ip_address,
                )
                return payment_id
    except (CashierNotFoundError, CashierValidationError):
        raise
    except DatabaseError as error:
        raise CashierValidationError(_extract_pg_error(error)) from error


def cancel_unpaid_order(order_id, reason, user_id, ip_address=None):
    cleaned_reason = (reason or '').strip()
    if not cleaned_reason:
        raise CashierValidationError('Vui lòng nhập lý do hủy đơn.', 'reason')

    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT order_id, order_status
                    FROM orders
                    WHERE order_id = %s
                    FOR UPDATE
                    """,
                    [order_id],
                )
                order = _row_as_dict(cursor)
                if order is None:
                    raise CashierNotFoundError()
                if order['order_status'] != ORDER_STATUS_PENDING:
                    raise CashierValidationError(
                        'Chỉ có thể hủy đơn hàng đang ở trạng thái Chờ thanh toán.'
                    )

                cursor.execute(
                    'SELECT fn_cancel_unpaid_order(%s, %s)',
                    [order_id, cleaned_reason],
                )
                _write_audit_log(
                    cursor=cursor,
                    user_id=user_id,
                    action='cashier.order.cancel',
                    table_name='orders',
                    record_id=order_id,
                    old_data={'order_status': ORDER_STATUS_PENDING},
                    new_data={
                        'order_status': ORDER_STATUS_CANCELLED,
                        'reason': cleaned_reason,
                    },
                    ip_address=ip_address,
                )
    except (CashierNotFoundError, CashierValidationError):
        raise
    except DatabaseError as error:
        raise CashierValidationError(_extract_pg_error(error)) from error


def list_payment_history(
    start_date=None,
    end_date=None,
    payment_method=None,
    keyword=None,
    limit=100,
):
    clauses = ["p.payment_status = 'SUCCESS'", "o.order_status <> %s"]
    params = [ORDER_STATUS_CANCELLED]

    if start_date:
        clauses.append("DATE(p.paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh') >= %s")
        params.append(start_date)
    if end_date:
        clauses.append("DATE(p.paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh') <= %s")
        params.append(end_date)
    if payment_method in (PAYMENT_METHOD_CASH, PAYMENT_METHOD_QR):
        clauses.append('p.payment_method = %s')
        params.append(payment_method)
    if keyword:
        cleaned = keyword.strip().lstrip('#')
        like = f'%{cleaned}%'
        clauses.append(
            """(
                CAST(o.order_id AS TEXT) ILIKE %s
                OR CAST(p.payment_id AS TEXT) ILIKE %s
                OR COALESCE(c.full_name, '') ILIKE %s
                OR COALESCE(c.phone, '') ILIKE %s
                OR COALESCE(p.transaction_ref, '') ILIKE %s
                OR COALESCE(pr.promo_code, '') ILIKE %s
            )"""
        )
        params.extend([like, like, like, like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}"

    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT p.payment_id,
                   p.order_id,
                   p.payment_method,
                   p.amount_paid,
                   p.cash_received,
                   p.change_amount,
                   p.paid_at,
                   p.transaction_ref,
                   p.payment_status,
                   o.subtotal_amount,
                   o.discount_amount,
                   o.total_amount,
                   o.order_status,
                   s.full_name AS order_staff_name,
                   c.full_name AS customer_name,
                   c.phone AS customer_phone,
                   pr.promo_code,
                   COALESCE(item_agg.total_cups, 0) AS total_cups
            FROM payments p
            JOIN orders o ON o.order_id = p.order_id
            JOIN staff s ON s.staff_id = o.staff_id
            LEFT JOIN customers c ON c.customer_id = o.customer_id
            LEFT JOIN promotions pr ON pr.promotion_id = o.promotion_id
            LEFT JOIN (
                SELECT order_id, SUM(quantity) AS total_cups
                FROM order_details
                GROUP BY order_id
            ) item_agg ON item_agg.order_id = o.order_id
            {where_sql}
            ORDER BY p.paid_at DESC, p.payment_id DESC
            LIMIT %s
            """,
            [*params, limit],
        )
        rows = _rows_as_dicts(cursor)

        cursor.execute(
            f"""
            SELECT COUNT(*) AS invoice_count,
                   COALESCE(SUM(p.amount_paid), 0) AS total_collected,
                   COALESCE(SUM(o.discount_amount), 0) AS total_discount,
                   COALESCE(SUM(CASE WHEN p.payment_method = %s
                                     THEN p.amount_paid ELSE 0 END), 0) AS cash_total,
                   COALESCE(SUM(CASE WHEN p.payment_method = %s
                                     THEN p.amount_paid ELSE 0 END), 0) AS qr_total
            FROM payments p
            JOIN orders o ON o.order_id = p.order_id
            LEFT JOIN customers c ON c.customer_id = o.customer_id
            LEFT JOIN promotions pr ON pr.promotion_id = o.promotion_id
            {where_sql}
            """,
            [PAYMENT_METHOD_CASH, PAYMENT_METHOD_QR, *params],
        )
        totals = _row_as_dict(cursor)

    return {
        'rows': rows,
        'totals': totals,
    }
