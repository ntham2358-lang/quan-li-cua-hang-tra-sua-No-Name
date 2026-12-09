from datetime import datetime, time

from django.db import IntegrityError, connection, transaction
from django.utils import timezone


class AttendanceValidationError(Exception):
    def __init__(self, message):
        self.message = message
        super().__init__(message)


class AttendanceNotFoundError(Exception):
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


def list_attendances(work_date=None, staff_id=None, shift_id=None):
    clauses = []
    params = []

    if work_date:
        clauses.append('a.work_date = %s')
        params.append(work_date)
    if staff_id:
        clauses.append('a.staff_id = %s')
        params.append(staff_id)
    if shift_id:
        clauses.append('a.shift_id = %s')
        params.append(shift_id)

    where = ('WHERE ' + ' AND '.join(clauses)) if clauses else ''

    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT a.attendance_id,
                   a.staff_id,
                   a.shift_id,
                   a.work_date,
                   a.check_in,
                   a.check_out,
                   a.note,
                   a.created_at,
                   s.full_name,
                   s.phone,
                   s.status AS staff_status,
                   sh.shift_name,
                   sh.start_time,
                   sh.end_time
            FROM attendances a
            JOIN staff s ON s.staff_id = a.staff_id
            JOIN shifts sh ON sh.shift_id = a.shift_id
            {where}
            ORDER BY a.work_date DESC, sh.start_time, s.full_name
            """,
            params,
        )
        return _rows_as_dicts(cursor)


def get_attendance(attendance_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT a.attendance_id,
                   a.staff_id,
                   a.shift_id,
                   a.work_date,
                   a.check_in,
                   a.check_out,
                   a.note,
                   a.created_at,
                   s.full_name,
                   sh.shift_name,
                   sh.start_time,
                   sh.end_time
            FROM attendances a
            JOIN staff s ON s.staff_id = a.staff_id
            JOIN shifts sh ON sh.shift_id = a.shift_id
            WHERE a.attendance_id = %s
            """,
            [attendance_id],
        )
        row = _row_as_dict(cursor)
    if row is None:
        raise AttendanceNotFoundError()
    return row


def assign_attendance(staff_id, shift_id, work_date, note=None):
    """Phân ca: tạo bản ghi chấm công (chưa check-in)."""
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO attendances (staff_id, shift_id, work_date, note)
                    VALUES (%s, %s, %s, %s)
                    RETURNING attendance_id
                    """,
                    [staff_id, shift_id, work_date, note or None],
                )
                return _row_as_dict(cursor)['attendance_id']
    except IntegrityError:
        raise AttendanceValidationError(
            'Nhân viên đã được phân ca này trong ngày đã chọn.'
        )


def check_in(attendance_id, check_in_at=None):
    moment = check_in_at or timezone.now()
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT attendance_id, check_in, check_out
                FROM attendances
                WHERE attendance_id = %s
                FOR UPDATE
                """,
                [attendance_id],
            )
            row = _row_as_dict(cursor)
            if row is None:
                raise AttendanceNotFoundError()
            if row['check_in'] is not None:
                raise AttendanceValidationError('Ca này đã check-in.')

            cursor.execute(
                """
                UPDATE attendances
                SET check_in = %s
                WHERE attendance_id = %s
                """,
                [moment, attendance_id],
            )


def check_out(attendance_id, check_out_at=None):
    moment = check_out_at or timezone.now()
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT attendance_id, check_in, check_out
                FROM attendances
                WHERE attendance_id = %s
                FOR UPDATE
                """,
                [attendance_id],
            )
            row = _row_as_dict(cursor)
            if row is None:
                raise AttendanceNotFoundError()
            if row['check_in'] is None:
                raise AttendanceValidationError(
                    'Chưa check-in, không thể check-out.'
                )
            if row['check_out'] is not None:
                raise AttendanceValidationError('Ca này đã check-out.')
            if moment < row['check_in']:
                raise AttendanceValidationError(
                    'Giờ check-out phải sau giờ check-in.'
                )

            cursor.execute(
                """
                UPDATE attendances
                SET check_out = %s
                WHERE attendance_id = %s
                """,
                [moment, attendance_id],
            )


def update_attendance_note(attendance_id, note):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE attendances
            SET note = %s
            WHERE attendance_id = %s
            RETURNING attendance_id
            """,
            [note or None, attendance_id],
        )
        if _row_as_dict(cursor) is None:
            raise AttendanceNotFoundError()


def delete_attendance(attendance_id):
    """Chỉ xóa phân ca chưa check-in."""
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT attendance_id, check_in
                FROM attendances
                WHERE attendance_id = %s
                FOR UPDATE
                """,
                [attendance_id],
            )
            row = _row_as_dict(cursor)
            if row is None:
                raise AttendanceNotFoundError()
            if row['check_in'] is not None:
                raise AttendanceValidationError(
                    'Không thể xóa ca đã check-in.'
                )
            cursor.execute(
                'DELETE FROM attendances WHERE attendance_id = %s',
                [attendance_id],
            )


def attendance_summary(work_date):
    """Thống kê nhanh trong một ngày."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                COUNT(*) AS total_assigned,
                COUNT(check_in) AS total_checked_in,
                COUNT(check_out) AS total_checked_out,
                COUNT(*) FILTER (
                    WHERE check_in IS NULL
                ) AS total_not_started
            FROM attendances
            WHERE work_date = %s
            """,
            [work_date],
        )
        return _row_as_dict(cursor)
