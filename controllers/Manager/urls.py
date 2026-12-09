from django.urls import path

from controllers.Manager import manager_controller

urlpatterns = [
    path('', manager_controller.manager_dashboard, name='manager-dashboard'),

    # ----- Nhân viên -----
    path('staff/', manager_controller.manager_staff, name='manager-staff'),
    path(
        'staff/new/',
        manager_controller.manager_staff_create,
        name='manager-staff-create',
    ),
    path(
        'staff/<int:staff_id>/edit/',
        manager_controller.manager_staff_edit,
        name='manager-staff-edit',
    ),

    # ----- Ca làm -----
    path('shifts/', manager_controller.manager_shifts, name='manager-shifts'),
    path(
        'shifts/new/',
        manager_controller.manager_shift_create,
        name='manager-shift-create',
    ),
    path(
        'shifts/<int:shift_id>/edit/',
        manager_controller.manager_shift_edit,
        name='manager-shift-edit',
    ),
    path(
        'shifts/<int:shift_id>/toggle/',
        manager_controller.manager_shift_toggle,
        name='manager-shift-toggle',
    ),

    # ----- Chấm công -----
    path(
        'attendances/',
        manager_controller.manager_attendances,
        name='manager-attendances',
    ),
    path(
        'attendances/assign/',
        manager_controller.manager_attendance_assign,
        name='manager-attendance-assign',
    ),
    path(
        'attendances/<int:attendance_id>/check-in/',
        manager_controller.manager_attendance_check_in,
        name='manager-attendance-check-in',
    ),
    path(
        'attendances/<int:attendance_id>/check-out/',
        manager_controller.manager_attendance_check_out,
        name='manager-attendance-check-out',
    ),
    path(
        'attendances/<int:attendance_id>/delete/',
        manager_controller.manager_attendance_delete,
        name='manager-attendance-delete',
    ),

    # ----- Placeholder các mục khác -----
    path(
        'inventory/',
        manager_controller.manager_inventory,
        name='manager-inventory',
    ),
    path(
        'recipes/',
        manager_controller.manager_recipes,
        name='manager-recipes',
    ),
    path(
        'reports/',
        manager_controller.manager_reports,
        name='manager-reports',
    ),
    path(
        'approvals/',
        manager_controller.manager_approvals,
        name='manager-approvals',
    ),
]