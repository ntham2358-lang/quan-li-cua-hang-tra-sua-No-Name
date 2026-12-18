from django.db import connection, transaction


ORDER_STATE_FILTERS = {
    'pending': 'Đã thanh toán',
    'making': 'Đang pha chế',
    'done': 'Đã xong',
}

DB_TO_KDS_STATE = {
    'Đã thanh toán': 'pending',
    'Đang pha chế': 'making',
    'Đã xong': 'done',
}


def get_kds_orders(state='all'):
    sql = """
        SELECT o.order_id, o.order_status, o.note AS order_note, o.created_at,
               s.full_name AS staff_name,
               od.order_detail_id, od.product_name_snapshot,
               od.size_name_snapshot, od.sugar_level, od.ice_level,
               od.quantity, od.item_note,
               odt.topping_name_snapshot, odt.quantity AS topping_quantity
          FROM orders o
          JOIN staff s ON s.staff_id = o.staff_id
          LEFT JOIN order_details od ON od.order_id = o.order_id
          LEFT JOIN order_detail_toppings odt
                 ON odt.order_detail_id = od.order_detail_id
         WHERE o.order_status IN ('Đã thanh toán', 'Đang pha chế', 'Đã xong')
    """
    params = []
    if state in ORDER_STATE_FILTERS:
        sql += ' AND o.order_status = %s'
        params.append(ORDER_STATE_FILTERS[state])
    sql += ' ORDER BY o.created_at DESC, o.order_id DESC, od.order_detail_id ASC, odt.id ASC'

    orders_by_id = {}
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        for row in cursor.fetchall():
            (
                order_id,
                order_status,
                order_note,
                created_at,
                staff_name,
                detail_id,
                product_name,
                size_name,
                sugar_level,
                ice_level,
                quantity,
                item_note,
                topping_name,
                topping_quantity,
            ) = row
            order = orders_by_id.get(order_id)
            if order is None:
                order = {
                    'id': order_id,
                    'state': DB_TO_KDS_STATE[order_status],
                    'created_at': created_at,
                    'staff_name': staff_name,
                    'note': order_note or '',
                    'items': [],
                    '_items_by_id': {},
                }
                orders_by_id[order_id] = order

            if detail_id is None:
                continue
            item = order['_items_by_id'].get(detail_id)
            if item is None:
                item = {
                    'id': detail_id,
                    'name': product_name,
                    'size': size_name,
                    'sugar': sugar_level,
                    'ice': ice_level,
                    'quantity': quantity,
                    'note': item_note or '',
                    'toppings': [],
                }
                order['_items_by_id'][detail_id] = item
                order['items'].append(item)

            if topping_name:
                topping_label = topping_name
                if topping_quantity > 1:
                    topping_label += f' x{topping_quantity}'
                item['toppings'].append(topping_label)

    orders = list(orders_by_id.values())
    for order in orders:
        del order['_items_by_id']
    return orders


def update_kds_order_status(order_id, current_status, next_status):
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE orders
                   SET order_status = %s
                 WHERE order_id = %s
                   AND order_status = %s
                RETURNING order_id
                """,
                [next_status, order_id, current_status],
            )
            return cursor.fetchone() is not None
