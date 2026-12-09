from django.db import IntegrityError, connection, transaction


class ShiftValidationError(Exception):
    def __init__(self, field_name, message):
        self.field_name = field_name
        self.message = message
        super().__init__(message)


class ShiftNotFoundError(Exception):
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


def list_shifts(active_only=False):
    clause = 'WHERE is_active = TRUE' if active_only else ''
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT shift_id,
                   shift_name,
                   start_time,
                   end_time,
                   description,
                   is_active
            FROM shifts
            {clause}
            ORDER BY start_time, shift_name
            """
        )
        return _rows_as_dicts(cursor)


def get_shift(shift_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT shift_id,
                   shift_name,
                   start_time,
                   end_time,
                   description,
                   is_active
            FROM shifts
            WHERE shift_id = %s
            """,
            [shift_id],
        )
        row = _row_as_dict(cursor)
    if row is None:
        raise ShiftNotFoundError()
    return row


def create_shift(data):
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO shifts (
                        shift_name, start_time, end_time, description, is_active
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING shift_id
                    """,
                    [
                        data['shift_name'],
                        data['start_time'],
                        data['end_time'],
                        data.get('description') or None,
                        data.get('is_active', True),
                    ],
                )
                return _row_as_dict(cursor)['shift_id']
    except IntegrityError:
        raise ShiftValidationError(
            'shift_name',
            'Tên ca làm đã tồn tại.',
        )


def update_shift(shift_id, data):
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE shifts
                    SET shift_name = %s,
                        start_time = %s,
                        end_time = %s,
                        description = %s,
                        is_active = %s
                    WHERE shift_id = %s
                    RETURNING shift_id
                    """,
                    [
                        data['shift_name'],
                        data['start_time'],
                        data['end_time'],
                        data.get('description') or None,
                        data.get('is_active', True),
                        shift_id,
                    ],
                )
                if _row_as_dict(cursor) is None:
                    raise ShiftNotFoundError()
    except IntegrityError:
        raise ShiftValidationError(
            'shift_name',
            'Tên ca làm đã tồn tại.',
        )


def set_shift_active(shift_id, is_active):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE shifts
            SET is_active = %s
            WHERE shift_id = %s
            RETURNING shift_id
            """,
            [is_active, shift_id],
        )
        if _row_as_dict(cursor) is None:
            raise ShiftNotFoundError()
