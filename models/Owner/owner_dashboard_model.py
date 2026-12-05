from datetime import datetime, time, timedelta

from django.db import connection
from django.utils import timezone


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


def get_owner_dashboard():
    today = timezone.localdate()
    first_chart_day = today - timedelta(days=6)
    tomorrow = today + timedelta(days=1)

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COALESCE(SUM(net_revenue), 0) AS net_revenue,
                   COALESCE(SUM(paid_orders), 0) AS paid_orders,
                   COALESCE(SUM(total_discount), 0) AS total_discount
            FROM vw_daily_revenue
            WHERE revenue_date = %s
            """,
            [today],
        )
        today_summary = _row_as_dict(cursor)

        cursor.execute(
            """
            SELECT revenue_date, paid_orders, gross_collected,
                   total_discount, net_revenue
            FROM vw_daily_revenue
            WHERE revenue_date >= %s AND revenue_date < %s
            ORDER BY revenue_date
            """,
            [first_chart_day, tomorrow],
        )
        revenue_by_day = {
            row['revenue_date']: row
            for row in _rows_as_dicts(cursor)
        }

        cursor.execute(
            """
            SELECT COUNT(*) AS pending_approvals
            FROM approval_requests
            WHERE status = 'Chờ duyệt'
            """
        )
        approval_summary = _row_as_dict(cursor)

        cursor.execute(
            """
            SELECT ar.request_id, ar.request_type, ar.reference_id,
                   ar.content, ar.created_at, requester.full_name AS requester_name
            FROM approval_requests ar
            JOIN staff requester ON requester.staff_id = ar.created_by
            WHERE ar.status = 'Chờ duyệt'
            ORDER BY ar.created_at ASC, ar.request_id ASC
            LIMIT 4
            """
        )
        pending_approvals = _rows_as_dicts(cursor)

        cursor.execute(
            """
            SELECT ar.request_id, ar.request_type, ar.reference_id,
                   ar.status, ar.resolved_at, ar.resolution_note,
                   reviewer.full_name AS reviewer_name
            FROM approval_requests ar
            LEFT JOIN staff reviewer ON reviewer.staff_id = ar.approved_by
            WHERE ar.status IN ('Đã duyệt', 'Từ chối')
            ORDER BY ar.resolved_at DESC, ar.request_id DESC
            LIMIT 4
            """
        )
        recent_decisions = _rows_as_dicts(cursor)

    chart = []
    for offset in range(7):
        day = first_chart_day + timedelta(days=offset)
        row = revenue_by_day.get(day, {})
        chart.append({
            'date': day.isoformat(),
            'label': day.strftime('%d/%m'),
            'revenue': int(row.get('net_revenue') or 0),
        })

    return {
        'today': today_summary,
        'today_label': today.strftime('%d/%m/%Y'),
        'pending_count': approval_summary['pending_approvals'],
        'pending_approvals': pending_approvals,
        'recent_decisions': recent_decisions,
        'chart': chart,
        'chart_json': [
            {'label': point['label'], 'revenue': point['revenue']}
            for point in chart
        ],
    }


def get_revenue_report(start_date, end_date, payment_method='all'):
    query = """
        SELECT DATE(p.paid_at) AS revenue_date, p.payment_method,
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
    params = [
        _local_midnight(start_date),
        _local_midnight(end_date + timedelta(days=1)),
    ]
    if payment_method != 'all':
        query += ' AND p.payment_method = %s'
        params.append(payment_method)

    query += ' GROUP BY DATE(p.paid_at), p.payment_method ORDER BY revenue_date DESC, p.payment_method'

    with connection.cursor() as cursor:
        cursor.execute(query, params)
        rows = _rows_as_dicts(cursor)

    totals = {
        'paid_orders': sum(row['paid_orders'] for row in rows),
        'gross_collected': sum(row['gross_collected'] for row in rows),
        'total_discount': sum(row['total_discount'] for row in rows),
        'net_revenue': sum(row['net_revenue'] for row in rows),
    }
    return {'rows': rows, 'totals': totals}
