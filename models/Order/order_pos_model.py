import json
from django.db import DatabaseError, connection, transaction


class OrderValidationError(Exception):
    def __init__(self, message):
        super().__init__(message)
        self.message = message


class OrderNotFoundError(Exception):
    pass


def get_menu_data():
    """Lấy danh mục, món còn hàng, size đang hoạt động và topping còn hàng."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT category_id, category_name
              FROM categories
             WHERE is_active = TRUE
             ORDER BY category_id
            """
        )
        categories = [
            {'category_id': row[0], 'category_name': row[1]}
            for row in cursor.fetchall()
        ]

        cursor.execute(
            """
            SELECT p.product_id, p.category_id, c.category_name,
                   p.product_name, p.base_price, p.description, p.image_url, p.status
              FROM products p
              JOIN categories c ON c.category_id = p.category_id
             WHERE c.is_active = TRUE
               AND p.status IN ('Còn hàng', 'Hết hàng')
             ORDER BY p.category_id, p.product_name
            """
        )
        products = [
            {
                'product_id': row[0],
                'category_id': row[1],
                'category_name': row[2],
                'product_name': row[3],
                'base_price': float(row[4]),
                'description': row[5] or '',
                'image_url': row[6] or '',
                'status': row[7],
                'is_available': row[7] == 'Còn hàng',
            }
            for row in cursor.fetchall()
        ]

        cursor.execute(
            """
            SELECT size_id, size_name, extra_price
              FROM sizes
             WHERE is_active = TRUE
             ORDER BY extra_price, size_id
            """
        )
        sizes = [
            {
                'size_id': row[0],
                'size_name': row[1],
                'extra_price': float(row[2]),
            }
            for row in cursor.fetchall()
        ]

        cursor.execute(
            """
            SELECT topping_id, topping_name, price
              FROM toppings
             WHERE status = 'Còn hàng'
             ORDER BY topping_name
            """
        )
        toppings = [
            {
                'topping_id': row[0],
                'topping_name': row[1],
                'price': float(row[2]),
            }
            for row in cursor.fetchall()
        ]

    return {
        'categories': categories,
        'products': products,
        'sizes': sizes,
        'toppings': toppings,
    }


def create_pos_order(*, staff_id, user_id, items, order_note='', ip_address=None):
    """
    Tạo đơn hàng mới trong 1 transaction nguyên khối.
    Tận dụng trigger PostgreSQL tự động điền snapshot giá và tính line_total, total_amount.
    """
    if not items:
        raise OrderValidationError('Giỏ hàng đang trống, vui lòng chọn ít nhất 1 món.')

    valid_sugar = {'0%', '30%', '50%', '70%', '100%'}
    valid_ice = {'0%', '30%', '50%', '70%', '100%'}

    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO orders (staff_id, order_status, note)
                    VALUES (%s, 'Chờ thanh toán', %s)
                    RETURNING order_id
                    """,
                    [staff_id, (order_note or '').strip() or None],
                )
                order_id = cursor.fetchone()[0]

                for idx, item in enumerate(items, start=1):
                    product_id = int(item.get('product_id', 0))
                    size_id = int(item.get('size_id', 0))
                    quantity = int(item.get('quantity', 1))
                    sugar = str(item.get('sugar_level', '100%'))
                    ice = str(item.get('ice_level', '100%'))
                    item_note = str(item.get('item_note', '') or '').strip()[:255] or None
                    topping_ids = item.get('topping_ids') or []

                    if quantity <= 0:
                        raise OrderValidationError(f'Số lượng món thứ {idx} phải lớn hơn 0.')
                    if sugar not in valid_sugar or ice not in valid_ice:
                        raise OrderValidationError('Mức đường hoặc đá không hợp lệ.')

                    # Trigger trg_order_detail_snapshot sẽ tự ghi đè line_total và snapshot giá
                    cursor.execute(
                        """
                        INSERT INTO order_details (
                            order_id, product_id, size_id,
                            sugar_level, ice_level, quantity, item_note, line_total
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, 0)
                        RETURNING order_detail_id
                        """,
                        [order_id, product_id, size_id, sugar, ice, quantity, item_note],
                    )
                    detail_id = cursor.fetchone()[0]

                    for t_id in set(int(x) for x in topping_ids):
                        cursor.execute(
                            """
                            INSERT INTO order_detail_toppings (order_detail_id, topping_id, quantity)
                            VALUES (%s, %s, 1)
                            """,
                            [detail_id, t_id],
                        )

                cursor.execute(
                    "SELECT total_amount FROM orders WHERE order_id = %s",
                    [order_id],
                )
                total_amount = float(cursor.fetchone()[0] or 0)

                cursor.execute(
                    """
                    INSERT INTO audit_logs (user_id, action, table_name, record_id, new_data, ip_address)
                    VALUES (%s, 'CREATE_ORDER', 'orders', %s, %s::jsonb, %s)
                    """,
                    [
                        user_id,
                        order_id,
                        json.dumps({'item_count': len(items), 'total_amount': total_amount}),
                        ip_address,
                    ],
                )
                return order_id
    except DatabaseError as exc:
        msg = str(exc).split('\n')[0]
        raise OrderValidationError(f'Không thể tạo đơn: {msg}') from exc


def list_recent_orders(status_filter='all', limit=40):
    """Lấy danh sách đơn hàng gần đây để nhân viên Order theo dõi trạng thái."""
    where_clause = "WHERE DATE(o.created_at) = CURRENT_DATE"
    params = []

    if status_filter and status_filter != 'all':
        where_clause += " AND o.order_status = %s"
        params.append(status_filter)

    params.append(limit)

    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT o.order_id, o.created_at, o.subtotal_amount, o.discount_amount,
                   o.total_amount, o.order_status, o.note,
                   s.full_name AS staff_name,
                   c.full_name AS customer_name, c.phone AS customer_phone
              FROM orders o
              JOIN staff s ON s.staff_id = o.staff_id
              LEFT JOIN customers c ON c.customer_id = o.customer_id
              {where_clause}
             ORDER BY o.created_at DESC, o.order_id DESC
             LIMIT %s
            """,
            params,
        )
        orders = []
        order_ids = []
        for row in cursor.fetchall():
            oid = row[0]
            order_ids.append(oid)
            orders.append(
                {
                    'order_id': oid,
                    'code': f'#{oid:05d}',
                    'created_at': row[1],
                    'subtotal_amount': float(row[2]),
                    'discount_amount': float(row[3]),
                    'total_amount': float(row[4]),
                    'order_status': row[5],
                    'note': row[6] or '',
                    'staff_name': row[7],
                    'customer_name': row[8] or 'Khách lẻ',
                    'customer_phone': row[9] or '',
                    'can_cancel': row[5] == 'Chờ thanh toán',
                    'items': [],
                }
            )

        if order_ids:
            cursor.execute(
                """
                SELECT od.order_detail_id, od.order_id, od.product_name_snapshot,
                       od.size_name_snapshot, od.sugar_level, od.ice_level,
                       od.quantity, od.item_note, od.line_total
                  FROM order_details od
                 WHERE od.order_id = ANY(%s)
                 ORDER BY od.order_detail_id
                """,
                [order_ids],
            )
            details_map = {}
            detail_ids = []
            orders_map = {o['order_id']: o for o in orders}

            for d_row in cursor.fetchall():
                did = d_row[0]
                detail_ids.append(did)
                item_obj = {
                    'order_detail_id': did,
                    'product_name': d_row[2],
                    'size_name': d_row[3],
                    'sugar_level': d_row[4],
                    'ice_level': d_row[5],
                    'quantity': d_row[6],
                    'item_note': d_row[7] or '',
                    'line_total': float(d_row[8]),
                    'toppings': [],
                }
                details_map[did] = item_obj
                orders_map[d_row[1]]['items'].append(item_obj)

            if detail_ids:
                cursor.execute(
                    """
                    SELECT order_detail_id, topping_name_snapshot, price_snapshot
                      FROM order_detail_toppings
                     WHERE order_detail_id = ANY(%s)
                     ORDER BY id
                    """,
                    [detail_ids],
                )
                for t_row in cursor.fetchall():
                    if t_row[0] in details_map:
                        details_map[t_row[0]]['toppings'].append(
                            {'name': t_row[1], 'price': float(t_row[2])}
                        )

    return orders


def cancel_order_by_staff(*, order_id, reason, user_id, ip_address=None):
    """Chỉ cho phép hủy đơn khi trạng thái còn là 'Chờ thanh toán'."""
    clean_reason = (reason or '').strip() or 'Khách đổi ý tại quầy'
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT order_status FROM orders WHERE order_id = %s FOR UPDATE",
                    [order_id],
                )
                row = cursor.fetchone()
                if not row:
                    raise OrderNotFoundError()
                if row[0] != 'Chờ thanh toán':
                    raise OrderValidationError(
                        f'Không thể hủy đơn #{order_id:05d} vì đơn đang ở trạng thái "{row[0]}".'
                    )

                cursor.execute(
                    "SELECT fn_cancel_unpaid_order(%s, %s)",
                    [order_id, clean_reason],
                )
                cursor.execute(
                    """
                    INSERT INTO audit_logs (user_id, action, table_name, record_id, new_data, ip_address)
                    VALUES (%s, 'CANCEL_UNPAID_ORDER', 'orders', %s, %s::jsonb, %s)
                    """,
                    [user_id, order_id, json.dumps({'reason': clean_reason}), ip_address],
                )
    except DatabaseError as exc:
        msg = str(exc).split('\n')[0]
        raise OrderValidationError(msg) from exc
    
    def list_ready_orders_today():
        """Lấy danh sách đơn hàng hôm nay đang ở trạng thái 'Đã xong' để báo nhân viên Order lấy nước."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    o.order_id,
                    o.note AS order_note,
                    to_char(o.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh', 'HH24:MI') AS created_time
                FROM orders o
                WHERE o.order_status = 'Đã xong'
                  AND (o.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
                      = (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
                ORDER BY o.order_id DESC
                """
            )
            order_rows = cursor.fetchall()
            if not order_rows:
                return []

            order_ids = [row[0] for row in order_rows]
            cursor.execute(
                """
                SELECT
                    od.order_id,
                    od.quantity,
                    od.product_name_snapshot,
                    od.size_name_snapshot
                FROM order_details od
                WHERE od.order_id = ANY(%s)
                ORDER BY od.order_detail_id ASC
                """,
                [order_ids],
            )
            items_by_order = {oid: [] for oid in order_ids}
            for row in cursor.fetchall():
                items_by_order[row[0]].append(
                    f"{row[1]}x {row[2]} (Size {row[3]})"
                )

            return [
                {
                    'order_id': row[0],
                    'order_code': f'#{row[0]:05d}',
                    'order_note': row[1] or '',
                    'created_time': row[2],
                    'summary': ', '.join(items_by_order.get(row[0], [])),
                }
                for row in order_rows
            ]
    except DatabaseError:
        return []