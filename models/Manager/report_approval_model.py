from datetime import datetime, time, timedelta
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

APPROVAL_TYPES = (
    'Hủy hóa đơn',
    'Nhập hàng lớn',
    'Sửa giá',
    'Khác',
)

APPROVAL_STATUSES = (
    'Chờ duyệt',
    'Đã duyệt',
    'Từ chối',
)


class ApprovalValidationError(Exception):
    def __init__(self, message):
        self.message = message
        super().__init__(message)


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


def _local_midnight(day):
    return timezone.make_aware(
        datetime.combine(day, time.min),
        timezone.get_current_timezone(),
    )


# ---------------------------------------------------------------------------
# Gửi & theo dõi yêu cầu phê duyệt (approval_requests)
# ---------------------------------------------------------------------------

def list_approval_requests(status=None, request_type=None, limit=100):
    clauses = []
    params = []
    if status:
        clauses.append('ar.status = %s')
        params.append(status)
    if request_type:
        clauses.append('ar.request_type = %s')
        params.append(request_type)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ''
    params.append(limit)
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT ar.request_id, ar.request_type, ar.reference_id,
                   ar.content, ar.status, ar.created_at,
                   ar.resolved_at, ar.resolution_note,
                   requester.full_name AS requester_name,
                   reviewer.full_name AS reviewer_name
            FROM approval_requests ar
            JOIN staff requester ON requester.staff_id = ar.created_by
            LEFT JOIN staff reviewer ON reviewer.staff_id = ar.approved_by
            {where_sql}
            ORDER BY ar.created_at DESC, ar.request_id DESC
            LIMIT %s
            """,
            params,
        )
        return _rows_as_dicts(cursor)


def approval_summary():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*) FILTER (WHERE status = 'Chờ duyệt') AS pending_count,
                   COUNT(*) FILTER (WHERE status = 'Đã duyệt') AS approved_count,
                   COUNT(*) FILTER (WHERE status = 'Từ chối') AS rejected_count
            FROM approval_requests
            """
        )
        return _row_as_dict(cursor)


def create_approval_request(staff_id, request_type, content, reference_id=None):
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO approval_requests (
                        created_by, request_type, reference_id, content, status
                    )
                    VALUES (%s, %s, %s, %s, 'Chờ duyệt')
                    RETURNING request_id
                    """,
                    [staff_id, request_type, reference_id, content],
                )
                return _row_as_dict(cursor)['request_id']
    except IntegrityError as error:
        raise ApprovalValidationError(
            'Không thể gửi yêu cầu phê duyệt. Vui lòng kiểm tra lại dữ liệu.'
        ) from error


# ---------------------------------------------------------------------------
# Báo cáo quản trị (Doanh thu, Bán chạy, Tồn kho, Giờ công)
# ---------------------------------------------------------------------------

def get_revenue_report(start_date, end_date, payment_method='all'):
    start_dt = _local_midnight(start_date)
    end_dt = _local_midnight(end_date + timedelta(days=1))

    query = """
        SELECT DATE(p.paid_at) AS revenue_date,
               p.payment_method,
               COUNT(*) AS paid_orders,
               COALESCE(SUM(p.amount_paid), 0) AS gross_collected,
               COALESCE(SUM(o.discount_amount), 0) AS total_discount,
               COALESCE(SUM(o.total_amount), 0) AS net_revenue
        FROM payments p
        JOIN orders o ON o.order_id = p.order_id
        WHERE p.payment_status = 'SUCCESS'
          AND o.order_status <> 'Đã hủy'
          AND p.paid_at >= %s
          AND p.paid_at < %s
    """
    params = [start_dt, end_dt]
    if payment_method != 'all':
        query += ' AND p.payment_method = %s'
        params.append(payment_method)
    query += """
        GROUP BY DATE(p.paid_at), p.payment_method
        ORDER BY revenue_date DESC, p.payment_method ASC
    """

    with connection.cursor() as cursor:
        cursor.execute(query, params)
        rows = _rows_as_dicts(cursor)

    totals = {
        'paid_orders': sum(int(r['paid_orders'] or 0) for r in rows),
        'gross_collected': sum(int(r['gross_collected'] or 0) for r in rows),
        'total_discount': sum(int(r['total_discount'] or 0) for r in rows),
        'net_revenue': sum(int(r['net_revenue'] or 0) for r in rows),
    }
    return {'rows': rows, 'totals': totals}


def get_best_selling_products(start_date, end_date, limit=20):
    start_dt = _local_midnight(start_date)
    end_dt = _local_midnight(end_date + timedelta(days=1))
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT od.product_id,
                   od.product_name_snapshot AS product_name,
                   SUM(od.quantity) AS quantity_sold,
                   SUM(od.line_total) AS revenue
            FROM order_details od
            JOIN orders o ON o.order_id = od.order_id
            JOIN payments p ON p.order_id = o.order_id
                           AND p.payment_status = 'SUCCESS'
            WHERE o.order_status <> 'Đã hủy'
              AND p.paid_at >= %s
              AND p.paid_at < %s
            GROUP BY od.product_id, od.product_name_snapshot
            ORDER BY quantity_sold DESC, revenue DESC
            LIMIT %s
            """,
            [start_dt, end_dt, limit],
        )
        return _rows_as_dicts(cursor)


def get_inventory_report():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT ingredient_id, ingredient_name, unit,
                   total_in, total_out, current_stock
            FROM vw_inventory_movement_summary
            ORDER BY ingredient_name ASC
            """
        )
        movement_rows = _rows_as_dicts(cursor)

        cursor.execute(
            """
            SELECT ingredient_id, ingredient_name, unit,
                   stock_quantity, min_threshold, shortage_quantity
            FROM vw_low_stock_ingredients
            ORDER BY shortage_quantity DESC, ingredient_name ASC
            """
        )
        low_stock_rows = _rows_as_dicts(cursor)

    return {
        'movement_rows': movement_rows,
        'low_stock_rows': low_stock_rows,
    }


def get_staff_work_hours_report():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT staff_id, full_name, attended_shifts, total_work_hours
            FROM vw_staff_work_hours
            ORDER BY total_work_hours DESC, full_name ASC
            """
        )
        return _rows_as_dicts(cursor)