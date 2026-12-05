import json

from django.db import connection, transaction


class ApprovalNotPendingError(Exception):
    pass


def _rows_as_dicts(cursor):
    columns = [
        column.name if hasattr(column, 'name') else column[0]
        for column in cursor.description
    ]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def get_pending_approvals():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT ar.request_id, ar.request_type, ar.reference_id,
                   ar.content, ar.created_at, requester.full_name AS requester_name
            FROM approval_requests ar
            JOIN staff requester ON requester.staff_id = ar.created_by
            WHERE ar.status = 'Chờ duyệt'
            ORDER BY ar.created_at ASC, ar.request_id ASC
            """
        )
        return _rows_as_dicts(cursor)


def get_decision_history(limit=100):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT ar.request_id, ar.request_type, ar.reference_id,
                   ar.content, ar.status, ar.created_at, ar.resolved_at,
                   ar.resolution_note,
                   requester.full_name AS requester_name,
                   reviewer.full_name AS reviewer_name
            FROM approval_requests ar
            JOIN staff requester ON requester.staff_id = ar.created_by
            LEFT JOIN staff reviewer ON reviewer.staff_id = ar.approved_by
            WHERE ar.status IN ('Đã duyệt', 'Từ chối')
            ORDER BY ar.resolved_at DESC, ar.request_id DESC
            LIMIT %s
            """,
            [limit],
        )
        return _rows_as_dicts(cursor)


def resolve_approval(
    request_id,
    owner_staff_id,
    user_id,
    approved,
    resolution_note,
    ip_address,
):
    old_data = {
        'status': 'Chờ duyệt',
        'approved_by': None,
    }
    new_status = 'Đã duyệt' if approved else 'Từ chối'
    new_data = {
        'status': new_status,
        'approved_by': owner_staff_id,
        'resolution_note': resolution_note or None,
    }

    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT request_id
                FROM approval_requests
                WHERE request_id = %s AND status = 'Chờ duyệt'
                FOR UPDATE
                """,
                [request_id],
            )
            if cursor.fetchone() is None:
                raise ApprovalNotPendingError

            cursor.execute(
                'SELECT fn_resolve_approval(%s, %s, %s, %s)',
                [request_id, owner_staff_id, approved, resolution_note or None],
            )
            cursor.execute(
                """
                INSERT INTO audit_logs
                    (user_id, action, table_name, record_id,
                     old_data, new_data, ip_address)
                VALUES (%s, %s, 'approval_requests', %s,
                        %s::jsonb, %s::jsonb, %s::inet)
                """,
                [
                    user_id,
                    f'approval.{ "approved" if approved else "rejected" }',
                    request_id,
                    json.dumps(old_data),
                    json.dumps(new_data),
                    ip_address,
                ],
            )
