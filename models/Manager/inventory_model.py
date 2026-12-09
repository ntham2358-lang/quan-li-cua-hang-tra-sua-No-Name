from django.db import DatabaseError, IntegrityError, connection, transaction


class InventoryValidationError(Exception):
    def __init__(self, field_name, message):
        self.field_name = field_name
        self.message = message
        super().__init__(message)


class InventoryNotFoundError(Exception):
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


def list_ingredients(keyword=None, only_low_stock=False, active_only=False):
    clauses = []
    params = []
    if keyword:
        clauses.append('(ingredient_name ILIKE %s OR unit ILIKE %s)')
        like = f'%{keyword}%'
        params.extend([like, like])
    if only_low_stock:
        clauses.append('stock_quantity <= min_threshold AND is_active = TRUE')
    if active_only:
        clauses.append('is_active = TRUE')

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ''
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT ingredient_id, ingredient_name, unit,
                   stock_quantity, min_threshold, is_active,
                   (stock_quantity <= min_threshold AND is_active = TRUE) AS is_low_stock,
                   updated_at
            FROM ingredients
            {where_sql}
            ORDER BY is_low_stock DESC, ingredient_name ASC
            """,
            params,
        )
        return _rows_as_dicts(cursor)


def get_ingredient(ingredient_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT ingredient_id, ingredient_name, unit,
                   stock_quantity, min_threshold, is_active,
                   created_at, updated_at
            FROM ingredients
            WHERE ingredient_id = %s
            """,
            [ingredient_id],
        )
        row = _row_as_dict(cursor)
        if row is None:
            raise InventoryNotFoundError()
        return row


def create_ingredient(data):
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO ingredients (
                        ingredient_name, unit, stock_quantity,
                        min_threshold, is_active
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING ingredient_id
                    """,
                    [
                        data['ingredient_name'],
                        data['unit'],
                        data['stock_quantity'],
                        data['min_threshold'],
                        data.get('is_active', True),
                    ],
                )
                return _row_as_dict(cursor)['ingredient_id']
    except IntegrityError as error:
        raise InventoryValidationError(
            'ingredient_name', 'Tên nguyên liệu đã tồn tại.'
        ) from error


def update_ingredient(ingredient_id, data):
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE ingredients
                    SET ingredient_name = %s,
                        unit = %s,
                        min_threshold = %s,
                        is_active = %s
                    WHERE ingredient_id = %s
                    RETURNING ingredient_id
                    """,
                    [
                        data['ingredient_name'],
                        data['unit'],
                        data['min_threshold'],
                        data.get('is_active', True),
                        ingredient_id,
                    ],
                )
                if _row_as_dict(cursor) is None:
                    raise InventoryNotFoundError()
    except IntegrityError as error:
        raise InventoryValidationError(
            'ingredient_name', 'Tên nguyên liệu đã tồn tại.'
        ) from error


def set_ingredient_active(ingredient_id, is_active):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE ingredients
            SET is_active = %s
            WHERE ingredient_id = %s
            RETURNING ingredient_id
            """,
            [is_active, ingredient_id],
        )
        if _row_as_dict(cursor) is None:
            raise InventoryNotFoundError()


def inventory_summary():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*) AS total_ingredients,
                   COUNT(*) FILTER (WHERE is_active = TRUE) AS active_ingredients,
                   COUNT(*) FILTER (
                       WHERE is_active = TRUE AND stock_quantity <= min_threshold
                   ) AS low_stock_count
            FROM ingredients
            """
        )
        return _row_as_dict(cursor)


# ---------------------------------------------------------------------------
# Phiếu nhập kho / Xuất hủy (stock_imports & stock_import_details)
# ---------------------------------------------------------------------------

VOUCHER_TYPES = (
    ('IMPORT', 'Phiếu nhập kho'),
    ('WASTE', 'Phiếu xuất hủy'),
)

VOUCHER_STATUSES = (
    'Nháp',
    'Hoàn thành',
    'Đã hủy',
)


def list_stock_vouchers(voucher_type=None, status=None):
    clauses = []
    params = []
    if voucher_type:
        clauses.append('si.voucher_type = %s')
        params.append(voucher_type)
    if status:
        clauses.append('si.status = %s')
        params.append(status)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ''
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT si.import_id, si.staff_id, s.full_name AS staff_name,
                   si.voucher_type, si.total_cost, si.status,
                   si.note, si.created_at, si.posted_at,
                   COUNT(d.id) AS item_count
            FROM stock_imports si
            JOIN staff s ON s.staff_id = si.staff_id
            LEFT JOIN stock_import_details d ON d.import_id = si.import_id
            {where_sql}
            GROUP BY si.import_id, s.full_name
            ORDER BY si.import_id DESC
            LIMIT 100
            """,
            params,
        )
        return _rows_as_dicts(cursor)


def get_stock_voucher(import_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT si.import_id, si.staff_id, s.full_name AS staff_name,
                   si.voucher_type, si.total_cost, si.status,
                   si.note, si.created_at, si.posted_at
            FROM stock_imports si
            JOIN staff s ON s.staff_id = si.staff_id
            WHERE si.import_id = %s
            """,
            [import_id],
        )
        row = _row_as_dict(cursor)
        if row is None:
            raise InventoryNotFoundError()
        return row


def list_voucher_details(import_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT d.id, d.import_id, d.ingredient_id,
                   i.ingredient_name, i.unit, i.stock_quantity,
                   d.quantity, d.unit_price,
                   (d.quantity * d.unit_price) AS line_cost
            FROM stock_import_details d
            JOIN ingredients i ON i.ingredient_id = d.ingredient_id
            WHERE d.import_id = %s
            ORDER BY d.id ASC
            """,
            [import_id],
        )
        return _rows_as_dicts(cursor)


def create_stock_voucher(staff_id, voucher_type, note=None):
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO stock_imports (staff_id, voucher_type, status, note)
                VALUES (%s, %s, 'Nháp', %s)
                RETURNING import_id
                """,
                [staff_id, voucher_type, note or None],
            )
            return _row_as_dict(cursor)['import_id']


def upsert_voucher_detail(import_id, ingredient_id, quantity, unit_price):
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT status
                FROM stock_imports
                WHERE import_id = %s
                FOR UPDATE
                """,
                [import_id],
            )
            voucher = _row_as_dict(cursor)
            if voucher is None:
                raise InventoryNotFoundError()
            if voucher['status'] != 'Nháp':
                raise InventoryValidationError(
                    '__all__', 'Chỉ được thêm/sửa nguyên liệu khi phiếu ở trạng thái Nháp.'
                )

            cursor.execute(
                """
                INSERT INTO stock_import_details (
                    import_id, ingredient_id, quantity, unit_price
                )
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (import_id, ingredient_id)
                DO UPDATE SET
                    quantity = EXCLUDED.quantity,
                    unit_price = EXCLUDED.unit_price
                """,
                [import_id, ingredient_id, quantity, unit_price],
            )
            _recalculate_draft_total(cursor, import_id)


def delete_voucher_detail(import_id, detail_id):
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT status
                FROM stock_imports
                WHERE import_id = %s
                FOR UPDATE
                """,
                [import_id],
            )
            voucher = _row_as_dict(cursor)
            if voucher is None:
                raise InventoryNotFoundError()
            if voucher['status'] != 'Nháp':
                raise InventoryValidationError(
                    '__all__', 'Chỉ được xóa dòng nguyên liệu khi phiếu đang là Nháp.'
                )

            cursor.execute(
                """
                DELETE FROM stock_import_details
                WHERE id = %s AND import_id = %s
                RETURNING id
                """,
                [detail_id, import_id],
            )
            if _row_as_dict(cursor) is None:
                raise InventoryNotFoundError()
            _recalculate_draft_total(cursor, import_id)


def _recalculate_draft_total(cursor, import_id):
    cursor.execute(
        """
        UPDATE stock_imports
        SET total_cost = (
            SELECT COALESCE(SUM(quantity * unit_price), 0)
            FROM stock_import_details
            WHERE import_id = %s
        )
        WHERE import_id = %s
        """,
        [import_id, import_id],
    )


def post_stock_voucher(import_id):
    """Chốt phiếu kho qua stored function fn_post_stock_document."""
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('SELECT fn_post_stock_document(%s)', [import_id])
    except DatabaseError as error:
        raw_message = str(error).splitlines()[0].strip()
        raise InventoryValidationError('__all__', raw_message) from error


def cancel_stock_voucher(import_id):
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE stock_imports
                SET status = 'Đã hủy'
                WHERE import_id = %s AND status = 'Nháp'
                RETURNING import_id
                """,
                [import_id],
            )
            if _row_as_dict(cursor) is None:
                raise InventoryValidationError(
                    '__all__', 'Chỉ có thể hủy phiếu đang ở trạng thái Nháp.'
                )


def list_stock_movements(ingredient_id=None, movement_type=None, limit=150):
    clauses = []
    params = []
    if ingredient_id:
        clauses.append('sm.ingredient_id = %s')
        params.append(ingredient_id)
    if movement_type:
        clauses.append('sm.movement_type = %s')
        params.append(movement_type)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ''
    params.append(limit)
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT sm.stock_movement_id, sm.ingredient_id,
                   i.ingredient_name, i.unit,
                   sm.movement_type, sm.quantity_change,
                   sm.reference_type, sm.reference_id,
                   sm.note, sm.created_at
            FROM stock_movements sm
            JOIN ingredients i ON i.ingredient_id = sm.ingredient_id
            {where_sql}
            ORDER BY sm.created_at DESC, sm.stock_movement_id DESC
            LIMIT %s
            """,
            params,
        )
        return _rows_as_dicts(cursor)