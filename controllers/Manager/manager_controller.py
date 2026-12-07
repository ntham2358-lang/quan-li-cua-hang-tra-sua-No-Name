from django.shortcuts import render

from controllers.Manager.manager_decorators import manager_required


@manager_required
def manager_dashboard(request):
    """Trang tổng quan Manager — khung sẵn, dữ liệu sẽ bổ sung sau."""
    return render(
        request,
        'Manager/dashboard.html',
        {
            'account': request.staff_account,
            'active_section': 'dashboard',
        },
    )


@manager_required
def manager_staff(request):
    """Quản lý nhân viên (placeholder)."""
    return render(
        request,
        'Manager/placeholder.html',
        {
            'account': request.staff_account,
            'active_section': 'staff',
            'page_title': 'Quản lý nhân viên',
            'page_eyebrow': 'NHÂN SỰ',
            'page_description': (
                'Danh sách nhân viên, trạng thái làm việc và thông tin liên hệ. '
                'Chức năng chi tiết sẽ được triển khai ở bước tiếp theo.'
            ),
        },
    )


@manager_required
def manager_shifts(request):
    """Quản lý ca làm & chấm công (placeholder)."""
    return render(
        request,
        'Manager/placeholder.html',
        {
            'account': request.staff_account,
            'active_section': 'shifts',
            'page_title': 'Ca làm & Chấm công',
            'page_eyebrow': 'NHÂN SỰ',
            'page_description': (
                'Quản lý ca làm việc, phân ca và theo dõi chấm công nhân viên. '
                'Chức năng chi tiết sẽ được triển khai ở bước tiếp theo.'
            ),
        },
    )


@manager_required
def manager_inventory(request):
    """Quản lý kho & nguyên liệu (placeholder)."""
    return render(
        request,
        'Manager/placeholder.html',
        {
            'account': request.staff_account,
            'active_section': 'inventory',
            'page_title': 'Kho & Nguyên liệu',
            'page_eyebrow': 'KHO',
            'page_description': (
                'Theo dõi tồn kho nguyên liệu, nhập xuất và cảnh báo thiếu hàng. '
                'Chức năng chi tiết sẽ được triển khai ở bước tiếp theo.'
            ),
        },
    )


@manager_required
def manager_recipes(request):
    """Quản lý công thức pha chế (placeholder)."""
    return render(
        request,
        'Manager/placeholder.html',
        {
            'account': request.staff_account,
            'active_section': 'recipes',
            'page_title': 'Công thức pha chế',
            'page_eyebrow': 'KHO',
            'page_description': (
                'Định lượng nguyên liệu theo từng sản phẩm và size. '
                'Chức năng chi tiết sẽ được triển khai ở bước tiếp theo.'
            ),
        },
    )


@manager_required
def manager_reports(request):
    """Báo cáo doanh thu & tồn kho (placeholder)."""
    return render(
        request,
        'Manager/placeholder.html',
        {
            'account': request.staff_account,
            'active_section': 'reports',
            'page_title': 'Báo cáo doanh thu & tồn kho',
            'page_eyebrow': 'BÁO CÁO',
            'page_description': (
                'Xem báo cáo doanh thu theo khoảng thời gian và tình hình tồn kho. '
                'Chức năng chi tiết sẽ được triển khai ở bước tiếp theo.'
            ),
        },
    )


@manager_required
def manager_approvals(request):
    """Gửi yêu cầu phê duyệt lên Owner (placeholder)."""
    return render(
        request,
        'Manager/placeholder.html',
        {
            'account': request.staff_account,
            'active_section': 'approvals',
            'page_title': 'Gửi yêu cầu phê duyệt',
            'page_eyebrow': 'PHÊ DUYỆT',
            'page_description': (
                'Tạo và theo dõi các yêu cầu gửi lên Chủ cửa hàng (Owner). '
                'Chức năng chi tiết sẽ được triển khai ở bước tiếp theo.'
            ),
        },
    )
