from django.db import IntegrityError, connection, transaction


class RecipeValidationError(Exception):
    def __init__(self, field_name, message):
        self.field_name = field_name
        self.message = message
        super().__init__(message)


class RecipeNotFoundError(Exception):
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


def list_drink_recipes(product_id, size_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT r.recipe_id, r.product_id, r.size_id, r.ingredient_id,
                   r.quantity_required, i.ingredient_name, i.unit, i.stock_quantity
            FROM recipes r
            JOIN ingredients i ON i.ingredient_id = r.ingredient_id
            WHERE r.product_id = %s
              AND r.size_id = %s
              AND r.topping_id IS NULL
            ORDER BY i.ingredient_name ASC
            """,
            [product_id, size_id],
        )
        return _rows_as_dicts(cursor)


def list_topping_recipes(topping_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT r.recipe_id, r.topping_id, r.ingredient_id,
                   r.quantity_required, i.ingredient_name, i.unit, i.stock_quantity
            FROM recipes r
            JOIN ingredients i ON i.ingredient_id = r.ingredient_id
            WHERE r.topping_id = %s
              AND r.product_id IS NULL
            ORDER BY i.ingredient_name ASC
            """,
            [topping_id],
        )
        return _rows_as_dicts(cursor)


def upsert_drink_recipe(product_id, size_id, ingredient_id, quantity_required):
    """Thêm hoặc cập nhật định lượng nguyên liệu cho cặp (Sản phẩm + Size)."""
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO recipes (
                        product_id, size_id, topping_id,
                        ingredient_id, quantity_required
                    )
                    VALUES (%s, %s, NULL, %s, %s)
                    ON CONFLICT (product_id, size_id, ingredient_id)
                        WHERE product_id IS NOT NULL
                    DO UPDATE SET quantity_required = EXCLUDED.quantity_required
                    RETURNING recipe_id
                    """,
                    [product_id, size_id, ingredient_id, quantity_required],
                )
                return _row_as_dict(cursor)['recipe_id']
    except IntegrityError as error:
        raise RecipeValidationError(
            '__all__', 'Không thể lưu công thức. Vui lòng kiểm tra lại dữ liệu.'
        ) from error


def upsert_topping_recipe(topping_id, ingredient_id, quantity_required):
    """Thêm hoặc cập nhật định lượng nguyên liệu cho Topping."""
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO recipes (
                        product_id, size_id, topping_id,
                        ingredient_id, quantity_required
                    )
                    VALUES (NULL, NULL, %s, %s, %s)
                    ON CONFLICT (topping_id, ingredient_id)
                        WHERE topping_id IS NOT NULL
                    DO UPDATE SET quantity_required = EXCLUDED.quantity_required
                    RETURNING recipe_id
                    """,
                    [topping_id, ingredient_id, quantity_required],
                )
                return _row_as_dict(cursor)['recipe_id']
    except IntegrityError as error:
        raise RecipeValidationError(
            '__all__', 'Không thể lưu công thức topping.'
        ) from error


def delete_recipe(recipe_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            DELETE FROM recipes
            WHERE recipe_id = %s
            RETURNING recipe_id
            """,
            [recipe_id],
        )
        if _row_as_dict(cursor) is None:
            raise RecipeNotFoundError()


def list_missing_drink_recipes():
    """Liệt kê các cặp (Sản phẩm còn bán + Size đang dùng) chưa có công thức."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT p.product_id, p.product_name, s.size_id, s.size_name
            FROM products p
            CROSS JOIN sizes s
            WHERE p.status = 'Còn hàng'
              AND s.is_active = TRUE
              AND NOT EXISTS (
                  SELECT 1 FROM recipes r
                  WHERE r.product_id = p.product_id
                    AND r.size_id = s.size_id
                    AND r.topping_id IS NULL
              )
            ORDER BY p.product_name ASC, s.extra_price ASC
            """
        )
        return _rows_as_dicts(cursor)


def list_missing_topping_recipes():
    """Liệt kê các Topping còn bán nhưng chưa khai báo định lượng."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT t.topping_id, t.topping_name
            FROM toppings t
            WHERE t.status = 'Còn hàng'
              AND NOT EXISTS (
                  SELECT 1 FROM recipes r
                  WHERE r.topping_id = t.topping_id
                    AND r.product_id IS NULL
              )
            ORDER BY t.topping_name ASC
            """
        )
        return _rows_as_dicts(cursor)