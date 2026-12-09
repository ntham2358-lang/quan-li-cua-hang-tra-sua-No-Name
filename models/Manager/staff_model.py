from django.db import IntegrityError, connection, transaction


STAFF_STATUSES = (
    'Đang làm việc',
    'Tạm nghỉ',
    'Nghỉ việc',
)


class StaffValidationError(Exception):
    def __init__(self, field_name, message):
        self.field_name = field_name
        self.message = message
        super().__init__(message)


class StaffNotFoundError(Exception):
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


def list_staff(status=None, keyword=None):
    """Danh sách nhân viên kèm username/role nếu có tài khoản."""
    clauses = []
    params = []

    if status:
        clauses.append('s.status = %s')
        params.append(status)

    if keyword:
        clauses.append(
            '(s.full_name ILIKE %s OR s.phone ILIKE %s OR s.email ILIKE %s '
            'OR u.username ILIKE %s)'
        )
        like = f'%{keyword}%'
        params.extend([like, like, like, like])

    where = ('WHERE ' + ' AND '.join(clauses)) if clauses else ''

    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT s.staff_id,
                   s.full_name,
                   s.phone,
                   s.email,
                   s.dob,
                   s.address,
                   s.hire_date,
                   s.status,
                   s.created_at,
                   s.updated_at,
                   u.user_id,
                   u.username,
                   u.status AS user_status,
                   r.role_name
            FROM staff s
            LEFT JOIN users u ON u.staff_id = s.staff_id
            LEFT JOIN roles r ON r.role_id = u.role_id
            {where}
            ORDER BY
                CASE s.status
                    WHEN 'Đang làm việc' THEN 0
                    WHEN 'Tạm nghỉ' THEN 1
                    ELSE 2
                END,
                s.full_name
            """,
            params,
        )
        return _rows_as_dicts(cursor)


def get_staff(staff_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT s.staff_id,
                   s.full_name,
                   s.phone,
                   s.email,
                   s.dob,
                   s.address,
                   s.hire_date,
                   s.status,
                   s.created_at,
                   s.updated_at,
                   u.user_id,
                   u.username,
                   u.status AS user_status,
                   r.role_name
            FROM staff s
            LEFT JOIN users u ON u.staff_id = s.staff_id
            LEFT JOIN roles r ON r.role_id = u.role_id
            WHERE s.staff_id = %s
            """,
            [staff_id],
        )
        row = _row_as_dict(cursor)
    if row is None:
        raise StaffNotFoundError()
    return row


def create_staff(data):
    """Tạo hồ sơ nhân viên (chưa tạo tài khoản đăng nhập)."""
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO staff (
                        full_name, phone, email, dob, address, hire_date, status
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING staff_id
                    """,
                    [
                        data['full_name'],
                        data['phone'],
                        data.get('email') or None,
                        data.get('dob') or None,
                        data.get('address') or None,
                        data['hire_date'],
                        data['status'],
                    ],
                )
                return _row_as_dict(cursor)['staff_id']
    except IntegrityError as error:
        _raise_duplicate(error)


def update_staff(staff_id, data):
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE staff
                    SET full_name = %s,
                        phone = %s,
                        email = %s,
                        dob = %s,
                        address = %s,
                        hire_date = %s,
                        status = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE staff_id = %s
                    RETURNING staff_id
                    """,
                    [
                        data['full_name'],
                        data['phone'],
                        data.get('email') or None,
                        data.get('dob') or None,
                        data.get('address') or None,
                        data['hire_date'],
                        data['status'],
                        staff_id,
                    ],
                )
                if _row_as_dict(cursor) is None:
                    raise StaffNotFoundError()
    except IntegrityError as error:
        _raise_duplicate(error)


def _raise_duplicate(error):
    cause = error.__cause__
    diagnostic = getattr(cause, 'diag', None)
    constraint_name = getattr(diagnostic, 'constraint_name', None)
    mapping = {
        'staff_phone_key': ('phone', 'Số điện thoại đã được sử dụng.'),
        'staff_email_key': ('email', 'Email đã được sử dụng.'),
    }
    field_name, message = mapping.get(
        constraint_name,
        ('__all__', 'Dữ liệu bị trùng. Vui lòng kiểm tra lại.'),
    )
    raise StaffValidationError(field_name, message)


def count_staff_by_status():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT status, COUNT(*) AS total
            FROM staff
            GROUP BY status
            """
        )
        rows = _rows_as_dicts(cursor)
    return {row['status']: row['total'] for row in rows}
