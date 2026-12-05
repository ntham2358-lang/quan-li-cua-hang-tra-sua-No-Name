import bcrypt
from django.db import IntegrityError, connection, transaction

from models.login.role_model import can_assign_role


class DuplicateAccountError(Exception):
    def __init__(self, field_name):
        self.field_name = field_name
        super().__init__(field_name)


class OwnerAlreadyExistsError(Exception):
    pass


def _row_as_dict(cursor):
    row = cursor.fetchone()
    if row is None:
        return None
    column_names = [
        column.name if hasattr(column, 'name') else column[0]
        for column in cursor.description
    ]
    return dict(zip(column_names, row))


def _hash_password(password):
    password_bytes = password.encode('utf-8')
    if len(password_bytes) > 72:
        raise ValueError('Password exceeds the bcrypt input limit.')
    return bcrypt.hashpw(
        password_bytes,
        bcrypt.gensalt(rounds=12),
    ).decode('ascii')


def _create_staff_and_user(cursor, role_id, account_data):
    cursor.execute(
        """
        INSERT INTO staff (full_name, phone, email, status)
        VALUES (%s, %s, %s, %s)
        RETURNING staff_id
        """,
        [
            account_data['full_name'],
            account_data['phone'],
            account_data.get('email') or None,
            'Đang làm việc',
        ],
    )
    staff_id = _row_as_dict(cursor)['staff_id']

    cursor.execute(
        """
        INSERT INTO users (staff_id, role_id, username, password_hash, status)
        VALUES (%s, %s, %s, %s, 'Active')
        RETURNING user_id
        """,
        [
            staff_id,
            role_id,
            account_data['username'],
            _hash_password(account_data['password']),
        ],
    )
    return _row_as_dict(cursor)['user_id']


def _raise_duplicate_account_error(error):
    cause = error.__cause__
    diagnostic = getattr(cause, 'diag', None)
    constraint_name = getattr(diagnostic, 'constraint_name', None)
    duplicate_fields = {
        'staff_phone_key': 'phone',
        'staff_email_key': 'email',
        'users_username_key': 'username',
    }
    field_name = duplicate_fields.get(constraint_name)
    if field_name is None:
        raise error
    raise DuplicateAccountError(field_name) from error


def create_staff_account(actor_role, account_data):
    target_role = account_data['role_name']
    if not can_assign_role(actor_role, target_role):
        raise PermissionError('Role assignment is not permitted.')

    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    'SELECT role_id FROM roles WHERE role_name = %s',
                    [target_role],
                )
                role_row = _row_as_dict(cursor)
                if role_row is None:
                    raise RuntimeError(
                        'Role data is missing. Initialize roles from the project SQL schema.'
                    )
                return _create_staff_and_user(
                    cursor,
                    role_row['role_id'],
                    account_data,
                )
    except IntegrityError as error:
        _raise_duplicate_account_error(error)


def create_initial_owner_account(account_data):
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT role_id FROM roles WHERE role_name = 'Owner' FOR UPDATE"
                )
                role_row = _row_as_dict(cursor)
                if role_row is None:
                    raise RuntimeError(
                        'Owner role is missing. Initialize roles from the project SQL schema.'
                    )
                cursor.execute(
                    'SELECT 1 FROM users WHERE role_id = %s LIMIT 1',
                    [role_row['role_id']],
                )
                if cursor.fetchone() is not None:
                    raise OwnerAlreadyExistsError
                return _create_staff_and_user(
                    cursor,
                    role_row['role_id'],
                    account_data,
                )
    except IntegrityError as error:
        _raise_duplicate_account_error(error)
