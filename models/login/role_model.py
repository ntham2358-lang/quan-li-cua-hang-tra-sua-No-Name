ROLE_PERMISSIONS = {
    'Owner': frozenset({
        'dashboard.view',
        'reports.view',
        'approvals.review',
        'accounts.manage',
    }),
    'Manager': frozenset({
        'dashboard.view',
        'menu.manage',
        'inventory.manage',
        'staff.manage',
        'shifts.manage',
        'customers.manage',
        'promotions.manage',
        'reports.view',
        'approvals.request',
        'accounts.manage',
    }),
    'Order': frozenset({
        'dashboard.view',
        'menu.view',
        'orders.create',
        'customers.lookup',
    }),
    'Cashier': frozenset({
        'dashboard.view',
        'orders.view',
        'payments.process',
        'customers.lookup',
    }),
    'Barista': frozenset({
        'dashboard.view',
        'kitchen.view',
        'kitchen.update',
    }),
}

PERMISSION_LABELS = {
    'accounts.manage': 'Quản lý tài khoản nhân viên',
    'approvals.request': 'Gửi yêu cầu phê duyệt',
    'approvals.review': 'Xem xét yêu cầu phê duyệt',
    'customers.lookup': 'Tra cứu khách hàng',
    'customers.manage': 'Quản lý khách hàng',
    'dashboard.view': 'Trang tổng quan',
    'inventory.manage': 'Quản lý kho và định lượng',
    'kitchen.update': 'Cập nhật trạng thái pha chế',
    'kitchen.view': 'Xem danh sách pha chế',
    'menu.manage': 'Quản lý menu và topping',
    'menu.view': 'Xem menu',
    'orders.create': 'Tạo đơn hàng',
    'orders.view': 'Xem đơn hàng chờ thanh toán',
    'payments.process': 'Xử lý thanh toán',
    'promotions.manage': 'Quản lý khuyến mãi',
    'reports.view': 'Xem báo cáo',
    'shifts.manage': 'Quản lý ca làm',
    'staff.manage': 'Quản lý nhân viên',
}

ROLE_CHOICES = (
    ('Owner', 'Chủ cửa hàng'),
    ('Manager', 'Quản lý'),
    ('Order', 'Nhân viên Order'),
    ('Cashier', 'Thu ngân'),
    ('Barista', 'Pha chế'),
)

ROLE_DESCRIPTIONS = {
    'Owner': 'Giám sát hoạt động, xem báo cáo và xử lý phê duyệt.',
    'Manager': 'Quản lý hoạt động cửa hàng và tài khoản nhân viên.',
    'Order': 'Tiếp nhận và tạo đơn hàng tại quầy.',
    'Cashier': 'Theo dõi đơn chờ thanh toán và xử lý thanh toán.',
    'Barista': 'Theo dõi danh sách pha chế và cập nhật trạng thái món.',
}

ROLE_SLUGS = {
    'Owner': 'owner',
    'Manager': 'manager',
    'Order': 'order-pos',
    'Cashier': 'cashier-pos',
    'Barista': 'barista-kds',
}

ROLE_WORKSPACE_TITLES = {
    'Owner': 'Dashboard giám sát',
    'Manager': 'Trang quản trị cửa hàng',
    'Order': 'POS · Tiếp nhận đơn',
    'Cashier': 'POS · Thanh toán',
    'Barista': 'KDS · Pha chế',
}


def has_permission(role_name, permission):
    return permission in ROLE_PERMISSIONS.get(role_name, ())


def can_assign_role(actor_role, target_role):
    if target_role not in ROLE_PERMISSIONS:
        return False
    if actor_role == 'Owner':
        return True
    return actor_role == 'Manager' and target_role != 'Owner'
