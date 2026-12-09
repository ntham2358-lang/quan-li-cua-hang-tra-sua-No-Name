from django.db import IntegrityError, connection, transaction

ITEM_STATUSES = (
    'Còn hàng',
    'Hết hàng',
    'Ngừng bán',
)


class MenuValidationError(Exception):
    def __init__(self, field_name, message):
        self.field_name = field_name
        self.message = message
        super().__init__(message)


class MenuNotFoundError(Exception):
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
# Categories
# ---------------------------------------------------------------------------

def list_categories(active_only=False):
    query = """
        SELECT c.category_id, c.category_name, c.description, c.is_active,
               c.created_at, COUNT(p.product_id) AS product_count
        FROM categories c
        LEFT JOIN products p ON p.category_id = c.category_id
    """
    if active_only:
        query += ' WHERE c.is_active = TRUE'
    query += ' GROUP BY c.category_id ORDER BY c.category_id ASC'
    with connection.cursor() as cursor:
        cursor.execute(query)
        return _rows_as_dicts(cursor)


def get_category(category_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT category_id, category_name, description, is_active, created_at
            FROM categories
            WHERE category_id = %s
            """,
            [category_id],
        )
        row = _row_as_dict(cursor)
        if row is None:
            raise MenuNotFoundError()
        return row


def create_category(data):
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO categories (category_name, description, is_active)
                    VALUES (%s, %s, %s)
                    RETURNING category_id
                    """,
                    [
                        data['category_name'],
                        data.get('description') or None,
                        data.get('is_active', True),
                    ],
                )
                return _row_as_dict(cursor)['category_id']
    except IntegrityError as error:
        raise MenuValidationError(
            'category_name', 'Tên danh mục đã tồn tại.'
        ) from error


def set_category_active(category_id, is_active):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE categories
            SET is_active = %s
            WHERE category_id = %s
            RETURNING category_id
            """,
            [is_active, category_id],
        )
        if _row_as_dict(cursor) is None:
            raise MenuNotFoundError()


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------

def list_products(category_id=None, status=None, keyword=None):
    clauses = []
    params = []
    if category_id:
        clauses.append('p.category_id = %s')
        params.append(category_id)
    if status:
        clauses.append('p.status = %s')
        params.append(status)
    if keyword:
        clauses.append('(p.product_name ILIKE %s OR COALESCE(p.description, \'\') ILIKE %s)')
        like = f'%{keyword}%'
        params.extend([like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ''
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT p.product_id, p.category_id, c.category_name,
                   p.product_name, p.base_price, p.description,
                   p.image_url, p.status, p.created_at, p.updated_at
            FROM products p
            JOIN categories c ON c.category_id = p.category_id
            {where_sql}
            ORDER BY p.product_id DESC
            """,
            params,
        )
        return _rows_as_dicts(cursor)


def get_product(product_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT product_id, category_id, product_name, base_price,
                   description, image_url, status, created_at, updated_at
            FROM products
            WHERE product_id = %s
            """,
            [product_id],
        )
        row = _row_as_dict(cursor)
        if row is None:
            raise MenuNotFoundError()
        return row


def create_product(data):
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO products (
                        category_id, product_name, base_price,
                        description, image_url, status
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING product_id
                    """,
                    [
                        data['category_id'],
                        data['product_name'],
                        data['base_price'],
                        data.get('description') or None,
                        data.get('image_url') or None,
                        data['status'],
                    ],
                )
                return _row_as_dict(cursor)['product_id']
    except IntegrityError as error:
        raise MenuValidationError(
            '__all__', 'Không thể lưu sản phẩm. Vui lòng kiểm tra lại dữ liệu.'
        ) from error


def update_product(product_id, data):
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE products
                    SET category_id = %s,
                        product_name = %s,
                        base_price = %s,
                        description = %s,
                        image_url = %s,
                        status = %s
                    WHERE product_id = %s
                    RETURNING product_id
                    """,
                    [
                        data['category_id'],
                        data['product_name'],
                        data['base_price'],
                        data.get('description') or None,
                        data.get('image_url') or None,
                        data['status'],
                        product_id,
                    ],
                )
                if _row_as_dict(cursor) is None:
                    raise MenuNotFoundError()
    except IntegrityError as error:
        raise MenuValidationError(
            '__all__', 'Không thể cập nhật sản phẩm.'
        ) from error


# ---------------------------------------------------------------------------
# Sizes
# ---------------------------------------------------------------------------

def list_sizes(active_only=False):
    query = """
        SELECT size_id, size_name, extra_price, is_active
        FROM sizes
    """
    if active_only:
        query += ' WHERE is_active = TRUE'
    query += ' ORDER BY extra_price ASC, size_id ASC'
    with connection.cursor() as cursor:
        cursor.execute(query)
        return _rows_as_dicts(cursor)


def get_size(size_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT size_id, size_name, extra_price, is_active
            FROM sizes
            WHERE size_id = %s
            """,
            [size_id],
        )
        row = _row_as_dict(cursor)
        if row is None:
            raise MenuNotFoundError()
        return row


def create_size(data):
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO sizes (size_name, extra_price, is_active)
                    VALUES (%s, %s, %s)
                    RETURNING size_id
                    """,
                    [
                        data['size_name'],
                        data['extra_price'],
                        data.get('is_active', True),
                    ],
                )
                return _row_as_dict(cursor)['size_id']
    except IntegrityError as error:
        raise MenuValidationError('size_name', 'Tên size đã tồn tại.') from error


def update_size(size_id, data):
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE sizes
                    SET size_name = %s, extra_price = %s, is_active = %s
                    WHERE size_id = %s
                    RETURNING size_id
                    """,
                    [
                        data['size_name'],
                        data['extra_price'],
                        data.get('is_active', True),
                        size_id,
                    ],
                )
                if _row_as_dict(cursor) is None:
                    raise MenuNotFoundError()
    except IntegrityError as error:
        raise MenuValidationError('size_name', 'Tên size đã tồn tại.') from error


# ---------------------------------------------------------------------------
# Toppings
# ---------------------------------------------------------------------------

def list_toppings(status=None):
    clauses = []
    params = []
    if status:
        clauses.append('status = %s')
        params.append(status)
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ''
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT topping_id, topping_name, price, status, created_at
            FROM toppings
            {where_sql}
            ORDER BY topping_id ASC
            """,
            params,
        )
        return _rows_as_dicts(cursor)


def get_topping(topping_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT topping_id, topping_name, price, status, created_at
            FROM toppings
            WHERE topping_id = %s
            """,
            [topping_id],
        )
        row = _row_as_dict(cursor)
        if row is None:
            raise MenuNotFoundError()
        return row


def create_topping(data):
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO toppings (topping_name, price, status)
                    VALUES (%s, %s, %s)
                    RETURNING topping_id
                    """,
                    [
                        data['topping_name'],
                        data['price'],
                        data['status'],
                    ],
                )
                return _row_as_dict(cursor)['topping_id']
    except IntegrityError as error:
        raise MenuValidationError(
            'topping_name', 'Tên topping đã tồn tại.'
        ) from error


def update_topping(topping_id, data):
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE toppings
                    SET topping_name = %s, price = %s, status = %s
                    WHERE topping_id = %s
                    RETURNING topping_id
                    """,
                    [
                        data['topping_name'],
                        data['price'],
                        data['status'],
                        topping_id,
                    ],
                )
                if _row_as_dict(cursor) is None:
                    raise MenuNotFoundError()
    except IntegrityError as error:
        raise MenuValidationError(
            'topping_name', 'Tên topping đã tồn tại.'
        ) from error