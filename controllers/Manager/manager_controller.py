from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from controllers.Manager.manager_decorators import manager_required
from controllers.Manager.manager_forms import (
    AttendanceAssignForm,
    AttendanceFilterForm,
    ShiftForm,
    StaffFilterForm,
    StaffForm,
)
from models.Manager.attendance_model import (
    AttendanceNotFoundError,
    AttendanceValidationError,
    assign_attendance,
    attendance_summary,
    check_in,
    check_out,
    delete_attendance,
    list_attendances,
)
from models.Manager.shift_model import (
    ShiftNotFoundError,
    ShiftValidationError,
    create_shift,
    get_shift,
    list_shifts,
    set_shift_active,
    update_shift,
)
from models.Manager.staff_model import (
    StaffNotFoundError,
    StaffValidationError,
    count_staff_by_status,
    create_staff,
    get_staff,
    list_staff,
    update_staff,
)


def _format_time(value):
    if value is None:
        return '—'
    if hasattr(value, 'strftime'):
        return value.strftime('%H:%M')
    return str(value)[:5]


def _format_datetime(value):
    if value is None:
        return '—'
    local = timezone.localtime(value) if timezone.is_aware(value) else value
    return local.strftime('%d/%m/%Y %H:%M')


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------


@manager_required
def manager_dashboard(request):
    today = timezone.localdate()
    status_counts = count_staff_by_status()
    summary = attendance_summary(today)
    active_shifts = list_shifts(active_only=True)

    return render(
        request,
        'Manager/dashboard.html',
        {
            'account': request.staff_account,
            'active_section': 'dashboard',
            'status_counts': status_counts,
            'attendance_summary': summary,
            'active_staff_count': status_counts.get('Đang làm việc', 0),
            'active_shifts_count': len(active_shifts),
            'today_label': today.strftime('%d/%m/%Y'),
        },
    )


# ---------------------------------------------------------------------------
# Staff
# ---------------------------------------------------------------------------


@manager_required
def manager_staff(request):
    form = StaffFilterForm(request.GET or None)
    status = None
    keyword = None
    if form.is_valid():
        status = form.cleaned_data.get('status') or None
        keyword = (form.cleaned_data.get('keyword') or '').strip() or None

    staff_list = list_staff(status=status, keyword=keyword)
    status_counts = count_staff_by_status()

    return render(
        request,
        'Manager/staff_list.html',
        {
            'account': request.staff_account,
            'active_section': 'staff',
            'form': form,
            'staff_list': staff_list,
            'status_counts': status_counts,
            'active_staff_count': status_counts.get('Đang làm việc', 0),
            'on_leave_count': status_counts.get('Tạm nghỉ', 0),
            'resigned_count': status_counts.get('Nghỉ việc', 0),
        },
    )



@manager_required
def manager_staff_create(request):
    form = StaffForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            create_staff(form.cleaned_data)
        except StaffValidationError as error:
            form.add_error(error.field_name, error.message)
        else:
            messages.success(request, 'Đã thêm nhân viên mới.')
            return redirect('manager-staff')

    return render(
        request,
        'Manager/staff_form.html',
        {
            'account': request.staff_account,
            'active_section': 'staff',
            'form': form,
            'page_title': 'Thêm nhân viên',
            'submit_label': 'Lưu nhân viên',
        },
    )


@manager_required
def manager_staff_edit(request, staff_id):
    try:
        staff = get_staff(staff_id)
    except StaffNotFoundError:
        messages.error(request, 'Không tìm thấy nhân viên.')
        return redirect('manager-staff')

    initial = {
        'full_name': staff['full_name'],
        'phone': staff['phone'],
        'email': staff['email'] or '',
        'dob': staff['dob'],
        'address': staff['address'] or '',
        'hire_date': staff['hire_date'],
        'status': staff['status'],
    }
    form = StaffForm(request.POST or None, initial=initial)

    if request.method == 'POST' and form.is_valid():
        try:
            update_staff(staff_id, form.cleaned_data)
        except StaffNotFoundError:
            messages.error(request, 'Không tìm thấy nhân viên.')
            return redirect('manager-staff')
        except StaffValidationError as error:
            form.add_error(error.field_name, error.message)
        else:
            messages.success(request, 'Đã cập nhật thông tin nhân viên.')
            return redirect('manager-staff')

    return render(
        request,
        'Manager/staff_form.html',
        {
            'account': request.staff_account,
            'active_section': 'staff',
            'form': form,
            'staff': staff,
            'page_title': f'Sửa: {staff["full_name"]}',
            'submit_label': 'Cập nhật',
        },
    )


# ---------------------------------------------------------------------------
# Shifts
# ---------------------------------------------------------------------------


@manager_required
def manager_shifts(request):
    shifts = list_shifts(active_only=False)
    for shift in shifts:
        shift['start_label'] = _format_time(shift['start_time'])
        shift['end_label'] = _format_time(shift['end_time'])

    return render(
        request,
        'Manager/shift_list.html',
        {
            'account': request.staff_account,
            'active_section': 'shifts',
            'shifts': shifts,
        },
    )


@manager_required
def manager_shift_create(request):
    form = ShiftForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            create_shift(form.cleaned_data)
        except ShiftValidationError as error:
            form.add_error(error.field_name, error.message)
        else:
            messages.success(request, 'Đã tạo ca làm mới.')
            return redirect('manager-shifts')

    return render(
        request,
        'Manager/shift_form.html',
        {
            'account': request.staff_account,
            'active_section': 'shifts',
            'form': form,
            'page_title': 'Thêm ca làm',
            'submit_label': 'Lưu ca làm',
        },
    )


@manager_required
def manager_shift_edit(request, shift_id):
    try:
        shift = get_shift(shift_id)
    except ShiftNotFoundError:
        messages.error(request, 'Không tìm thấy ca làm.')
        return redirect('manager-shifts')

    initial = {
        'shift_name': shift['shift_name'],
        'start_time': shift['start_time'],
        'end_time': shift['end_time'],
        'description': shift['description'] or '',
        'is_active': shift['is_active'],
    }
    form = ShiftForm(request.POST or None, initial=initial)

    if request.method == 'POST' and form.is_valid():
        try:
            update_shift(shift_id, form.cleaned_data)
        except ShiftNotFoundError:
            messages.error(request, 'Không tìm thấy ca làm.')
            return redirect('manager-shifts')
        except ShiftValidationError as error:
            form.add_error(error.field_name, error.message)
        else:
            messages.success(request, 'Đã cập nhật ca làm.')
            return redirect('manager-shifts')

    return render(
        request,
        'Manager/shift_form.html',
        {
            'account': request.staff_account,
            'active_section': 'shifts',
            'form': form,
            'page_title': f'Sửa ca: {shift["shift_name"]}',
            'submit_label': 'Cập nhật',
        },
    )


@manager_required
@require_POST
def manager_shift_toggle(request, shift_id):
    try:
        shift = get_shift(shift_id)
        set_shift_active(shift_id, not shift['is_active'])
        state = 'bật' if not shift['is_active'] else 'tắt'
        messages.success(request, f'Đã {state} ca "{shift["shift_name"]}".')
    except ShiftNotFoundError:
        messages.error(request, 'Không tìm thấy ca làm.')
    return redirect('manager-shifts')


# ---------------------------------------------------------------------------
# Attendance (chấm công / phân ca)
# ---------------------------------------------------------------------------


@manager_required
def manager_attendances(request):
    today = timezone.localdate()
    filter_form = AttendanceFilterForm(request.GET or None)

    work_date = today
    staff_id = None
    shift_id = None

    if filter_form.is_valid():
        work_date = filter_form.cleaned_data.get('work_date') or today
        staff_id = filter_form.cleaned_data.get('staff_id') or None
        shift_id = filter_form.cleaned_data.get('shift_id') or None
    elif not request.GET:
        filter_form = AttendanceFilterForm(initial={'work_date': today})

    rows = list_attendances(
        work_date=work_date,
        staff_id=staff_id,
        shift_id=shift_id,
    )
    for row in rows:
        row['check_in_label'] = _format_datetime(row['check_in'])
        row['check_out_label'] = _format_datetime(row['check_out'])
        row['start_label'] = _format_time(row['start_time'])
        row['end_label'] = _format_time(row['end_time'])
        if row['check_out']:
            row['status_label'] = 'Hoàn thành'
            row['status_class'] = 'done'
        elif row['check_in']:
            row['status_label'] = 'Đang làm'
            row['status_class'] = 'working'
        else:
            row['status_label'] = 'Chưa vào'
            row['status_class'] = 'pending'

    summary = attendance_summary(work_date)
    staff_options = list_staff(status='Đang làm việc')
    shift_options = list_shifts(active_only=True)
    assign_form = AttendanceAssignForm(
        initial={'work_date': work_date},
    )

    return render(
        request,
        'Manager/attendance_list.html',
        {
            'account': request.staff_account,
            'active_section': 'attendances',
            'filter_form': filter_form,
            'assign_form': assign_form,
            'rows': rows,
            'summary': summary,
            'work_date': work_date,
            'staff_options': staff_options,
            'shift_options': shift_options,
        },
    )


@manager_required
@require_POST
def manager_attendance_assign(request):
    form = AttendanceAssignForm(request.POST)
    if form.is_valid():
        try:
            assign_attendance(
                form.cleaned_data['staff_id'],
                form.cleaned_data['shift_id'],
                form.cleaned_data['work_date'],
                form.cleaned_data.get('note'),
            )
            messages.success(request, 'Đã phân ca cho nhân viên.')
        except AttendanceValidationError as error:
            messages.error(request, error.message)
    else:
        messages.error(request, 'Dữ liệu phân ca không hợp lệ.')

    return _redirect_attendances(request)


@manager_required
@require_POST
def manager_attendance_check_in(request, attendance_id):
    try:
        check_in(attendance_id)
        messages.success(request, 'Đã check-in.')
    except AttendanceNotFoundError:
        messages.error(request, 'Không tìm thấy bản ghi chấm công.')
    except AttendanceValidationError as error:
        messages.error(request, error.message)
    return _redirect_attendances(request)


@manager_required
@require_POST
def manager_attendance_check_out(request, attendance_id):
    try:
        check_out(attendance_id)
        messages.success(request, 'Đã check-out.')
    except AttendanceNotFoundError:
        messages.error(request, 'Không tìm thấy bản ghi chấm công.')
    except AttendanceValidationError as error:
        messages.error(request, error.message)
    return _redirect_attendances(request)


@manager_required
@require_POST
def manager_attendance_delete(request, attendance_id):
    try:
        delete_attendance(attendance_id)
        messages.success(request, 'Đã xóa phân ca.')
    except AttendanceNotFoundError:
        messages.error(request, 'Không tìm thấy bản ghi chấm công.')
    except AttendanceValidationError as error:
        messages.error(request, error.message)
    return _redirect_attendances(request)


def _redirect_attendances(request):
    work_date = request.POST.get('work_date') or request.GET.get('work_date')
    if work_date:
        return redirect(f'/manager/attendances/?work_date={work_date}')
    return redirect('manager-attendances')


# ---------------------------------------------------------------------------
# Placeholders còn lại
# ---------------------------------------------------------------------------


@manager_required
def manager_inventory(request):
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
