import logging
from datetime import timedelta

import bcrypt
from django.db import connection, transaction
from django.utils import timezone

logger = logging.getLogger(__name__)

MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_DURATION = timedelta(minutes=15)
BCRYPT_ROUNDS = 12
ACTIVE_STAFF_STATUS = 'Đang làm việc'

_ACCOUNT_QUERY = """
    SELECT u.user_id, u.staff_id, u.role_id, u.username, u.password_hash,
           u.status, u.failed_attempts, u.locked_until, r.role_name,
           s.full_name, s.status AS staff_status
    FROM users u
    JOIN roles r ON r.role_id = u.role_id
    JOIN staff s ON s.staff_id = u.staff_id
"""

_CURRENT_ACCOUNT_QUERY = """
    SELECT u.user_id, u.staff_id, u.role_id, u.username, u.status,
           r.role_name, s.full_name, s.status AS staff_status
    FROM users u
    JOIN roles r ON r.role_id = u.role_id
    JOIN staff s ON s.staff_id = u.staff_id
"""


def _row_as_dict(cursor):
    row = cursor.fetchone()
    if row is None:
        return None
    column_names = [
        column.name if hasattr(column, 'name') else column[0]
        for column in cursor.description
    ]
    return dict(zip(column_names, row))


def _public_account(account):
    return {
        key: account[key]
        for key in (
            'user_id',
            'staff_id',
            'role_id',
            'username',
            'role_name',
            'full_name',
        )
    }


def _password_matches(password, encoded_password, user_id):
    try:
        return bcrypt.checkpw(
            password.encode('utf-8'),
            encoded_password.encode('ascii'),
        )
    except ValueError:
        logger.error('Invalid bcrypt hash stored for user_id=%s', user_id)
        return False


def authenticate_user(username, password):
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                _ACCOUNT_QUERY
                + ' WHERE LOWER(u.username) = LOWER(%s) FOR UPDATE OF u',
                [username],
            )
            account = _row_as_dict(cursor)
            if account is None:
                return None

            now = timezone.now()
            if account['status'] == 'Locked':
                locked_until = account['locked_until']
                if locked_until is None or locked_until > now:
                    return None
                cursor.execute(
                    """
                    UPDATE users
                    SET status = 'Active', failed_attempts = 0, locked_until = NULL
                    WHERE user_id = %s
                    """,
                    [account['user_id']],
                )
                account['status'] = 'Active'
                account['failed_attempts'] = 0

            if (
                account['status'] != 'Active'
                or account['staff_status'] != ACTIVE_STAFF_STATUS
            ):
                return None

            if not _password_matches(
                password,
                account['password_hash'],
                account['user_id'],
            ):
                failed_attempts = account['failed_attempts'] + 1
                is_locked = failed_attempts >= MAX_LOGIN_ATTEMPTS
                cursor.execute(
                    """
                    UPDATE users
                    SET failed_attempts = %s, status = %s, locked_until = %s
                    WHERE user_id = %s
                    """,
                    [
                        failed_attempts,
                        'Locked' if is_locked else 'Active',
                        now + LOCKOUT_DURATION if is_locked else None,
                        account['user_id'],
                    ],
                )
                return None

            cursor.execute(
                """
                UPDATE users
                SET failed_attempts = 0, status = 'Active',
                    locked_until = NULL, last_login = %s
                WHERE user_id = %s
                """,
                [now, account['user_id']],
            )
            return _public_account(account)


def get_current_account(user_id):
    with connection.cursor() as cursor:
        cursor.execute(
            _CURRENT_ACCOUNT_QUERY + ' WHERE u.user_id = %s',
            [user_id],
        )
        account = _row_as_dict(cursor)

    if (
        account is None
        or account['status'] != 'Active'
        or account['staff_status'] != ACTIVE_STAFF_STATUS
    ):
        return None
    return _public_account(account)
