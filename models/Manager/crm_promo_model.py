from django.db import DatabaseError, IntegrityError, connection, transaction

DISCOUNT_TYPES = (
    ('FIXED', 'Giảm tiền cố định (₫)'),
    ('PERCENT', 'Giảm theo phần trăm (%)'),
)


class CrmPromoValidationError(Exception):
    def __init__(self, field_name, message):
        self.field_name = field_name
        self.message = message
        super().__init__(message)


class CrmPromoNotFoundError(Exception):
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


# ---------------------------------------------------------------------------
# Khách hàng thành viên & Điểm tích lũy (customers, loyalty_transactions)
# ---------------------------------------------------------------------------

def list_customers(keyword=None):
    clauses = []
    params = []
    if keyword:
        clauses.append('(c.full_name ILIKE %s OR c.phone ILIKE %s)')
        like = f'%{keyword}%'
        params.extend([like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ''
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT c.customer_id, c.full_name, c.phone, c.points,
                   c.created_at, c.updated_at,
                   COUNT(o.order_id) FILTER (WHERE o.order_status <> 'Đã hủy') AS order_count
            FROM customers c
            LEFT JOIN orders o ON o.customer_id = c.customer_id
            {where_sql}
            GROUP BY c.customer_id
            ORDER BY c.points DESC, c.customer_id DESC
            LIMIT 200
            """,
            params,
        )
        return _rows_as_dicts(cursor)


def get_customer(customer_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT customer_id, full_name, phone, points, created_at, updated_at
            FROM customers
            WHERE customer_id = %s
            """,
            [customer_id],
        )
        row = _row_as_dict(cursor)
        if row is None:
            raise CrmPromoNotFoundError()
        return row


def create_customer(data):
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO customers (full_name, phone, points)
                    VALUES (%s, %s, 0)
                    RETURNING customer_id
                    """,
                    [data['full_name'], data['phone']],
                )
                return _row_as_dict(cursor)['customer_id']
    except IntegrityError as error:
        raise CrmPromoValidationError(
            'phone', 'Số điện thoại này đã được đăng ký cho khách hàng khác.'
        ) from error


def update_customer(customer_id, data):
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE customers
                    SET full_name = %s, phone = %s
                    WHERE customer_id = %s
                    RETURNING customer_id
                    """,
                    [data['full_name'], data['phone'], customer_id],
                )
                if _row_as_dict(cursor) is None:
                    raise CrmPromoNotFoundError()
    except IntegrityError as error:
        raise CrmPromoValidationError(
            'phone', 'Số điện thoại này đã được đăng ký cho khách hàng khác.'
        ) from error


def list_loyalty_transactions(customer_id, limit=100):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT lt.loyalty_transaction_id, lt.customer_id, lt.order_id,
                   lt.transaction_type, lt.points_change, lt.description,
                   lt.created_at, s.full_name AS staff_name
            FROM loyalty_transactions lt
            LEFT JOIN staff s ON s.staff_id = lt.created_by
            WHERE lt.customer_id = %s
            ORDER BY lt.created_at DESC, lt.loyalty_transaction_id DESC
            LIMIT %s
            """,
            [customer_id, limit],
        )
        return _rows_as_dicts(cursor)


def adjust_customer_points(customer_id, points_change, description, staff_id):
    """Điều chỉnh điểm thành viên qua stored function fn_adjust_customer_points."""
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    'SELECT fn_adjust_customer_points(%s, %s, %s, %s)',
                    [customer_id, points_change, description, staff_id],
                )
    except DatabaseError as error:
        raw_message = str(error).splitlines()[0].strip()
        raise CrmPromoValidationError('points_change', raw_message) from error


def customer_summary():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*) AS total_customers,
                   COALESCE(SUM(points), 0) AS total_points
            FROM customers
            """
        )
        return _row_as_dict(cursor)


# ---------------------------------------------------------------------------
# Khuyến mãi / Mã giảm giá (promotions)
# ---------------------------------------------------------------------------

def list_promotions(state=None, keyword=None):
    clauses = []
    params = []
    if state == 'active':
        clauses.append('is_active = TRUE AND end_date >= CURRENT_DATE')
    elif state == 'expired':
        clauses.append('end_date < CURRENT_DATE')
    elif state == 'inactive':
        clauses.append('is_active = FALSE')

    if keyword:
        clauses.append('(promo_code ILIKE %s OR promo_name ILIKE %s)')
        like = f'%{keyword}%'
        params.extend([like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ''
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT promotion_id, promo_code, promo_name, min_order_value,
                   discount_type, discount_value, max_discount,
                   start_date, end_date, usage_limit, used_count,
                   is_active, created_at,
                   (end_date < CURRENT_DATE) AS is_expired,
                   (start_date > CURRENT_DATE) AS is_upcoming
            FROM promotions
            {where_sql}
            ORDER BY is_active DESC, end_date DESC, promotion_id DESC
            """,
            params,
        )
        return _rows_as_dicts(cursor)


def get_promotion(promotion_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT promotion_id, promo_code, promo_name, min_order_value,
                   discount_type, discount_value, max_discount,
                   start_date, end_date, usage_limit, used_count,
                   is_active, created_at
            FROM promotions
            WHERE promotion_id = %s
            """,
            [promotion_id],
        )
        row = _row_as_dict(cursor)
        if row is None:
            raise CrmPromoNotFoundError()
        return row


def create_promotion(data):
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO promotions (
                        promo_code, promo_name, min_order_value,
                        discount_type, discount_value, max_discount,
                        start_date, end_date, usage_limit, is_active
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING promotion_id
                    """,
                    [
                        data['promo_code'],
                        data['promo_name'],
                        data['min_order_value'],
                        data['discount_type'],
                        data['discount_value'],
                        data.get('max_discount'),
                        data['start_date'],
                        data['end_date'],
                        data.get('usage_limit'),
                        data.get('is_active', True),
                    ],
                )
                return _row_as_dict(cursor)['promotion_id']
    except IntegrityError as error:
        raise CrmPromoValidationError(
            'promo_code', 'Mã khuyến mãi này đã tồn tại.'
        ) from error


def update_promotion(promotion_id, data):
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE promotions
                    SET promo_code = %s,
                        promo_name = %s,
                        min_order_value = %s,
                        discount_type = %s,
                        discount_value = %s,
                        max_discount = %s,
                        start_date = %s,
                        end_date = %s,
                        usage_limit = %s,
                        is_active = %s
                    WHERE promotion_id = %s
                    RETURNING promotion_id
                    """,
                    [
                        data['promo_code'],
                        data['promo_name'],
                        data['min_order_value'],
                        data['discount_type'],
                        data['discount_value'],
                        data.get('max_discount'),
                        data['start_date'],
                        data['end_date'],
                        data.get('usage_limit'),
                        data.get('is_active', True),
                        promotion_id,
                    ],
                )
                if _row_as_dict(cursor) is None:
                    raise CrmPromoNotFoundError()
    except IntegrityError as error:
        raise CrmPromoValidationError(
            'promo_code', 'Mã khuyến mãi này đã tồn tại.'
        ) from error


def set_promotion_active(promotion_id, is_active):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE promotions
            SET is_active = %s
            WHERE promotion_id = %s
            RETURNING promotion_id
            """,
            [is_active, promotion_id],
        )
        if _row_as_dict(cursor) is None:
            raise CrmPromoNotFoundError()