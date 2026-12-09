from django import forms
from django.core.exceptions import ValidationError

from models.Manager.staff_model import STAFF_STATUSES


class StaffFilterForm(forms.Form):
    status = forms.ChoiceField(
        required=False,
        choices=[('', 'Tất cả trạng thái')]
        + [(s, s) for s in STAFF_STATUSES],
        label='Trạng thái',
    )
    keyword = forms.CharField(
        required=False,
        max_length=100,
        label='Tìm kiếm',
        widget=forms.TextInput(
            attrs={'placeholder': 'Tên, SĐT, email, username...'}
        ),
    )


class StaffForm(forms.Form):
    full_name = forms.CharField(max_length=100, label='Họ và tên')
    phone = forms.CharField(max_length=15, label='Số điện thoại')
    email = forms.EmailField(required=False, label='Email')
    dob = forms.DateField(
        required=False,
        label='Ngày sinh',
        input_formats=['%Y-%m-%d'],
        widget=forms.DateInput(attrs={'type': 'date'}),
    )
    address = forms.CharField(
        required=False,
        label='Địa chỉ',
        widget=forms.Textarea(attrs={'rows': 2}),
    )
    hire_date = forms.DateField(
        label='Ngày vào làm',
        input_formats=['%Y-%m-%d'],
        widget=forms.DateInput(attrs={'type': 'date'}),
    )
    status = forms.ChoiceField(
        choices=[(s, s) for s in STAFF_STATUSES],
        label='Trạng thái',
        initial='Đang làm việc',
    )

    def clean_phone(self):
        phone = self.cleaned_data['phone'].strip()
        if not phone:
            raise ValidationError('Số điện thoại không được để trống.')
        return phone

    def clean_full_name(self):
        name = self.cleaned_data['full_name'].strip()
        if len(name) < 2:
            raise ValidationError('Họ tên quá ngắn.')
        return name


class ShiftForm(forms.Form):
    shift_name = forms.CharField(max_length=50, label='Tên ca')
    start_time = forms.TimeField(
        label='Giờ bắt đầu',
        input_formats=['%H:%M', '%H:%M:%S'],
        widget=forms.TimeInput(attrs={'type': 'time'}),
    )
    end_time = forms.TimeField(
        label='Giờ kết thúc',
        input_formats=['%H:%M', '%H:%M:%S'],
        widget=forms.TimeInput(attrs={'type': 'time'}),
    )
    description = forms.CharField(
        required=False,
        label='Mô tả',
        widget=forms.Textarea(attrs={'rows': 2}),
    )
    is_active = forms.BooleanField(
        required=False,
        initial=True,
        label='Đang áp dụng',
    )

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get('start_time')
        end = cleaned.get('end_time')
        if start and end and end <= start:
            self.add_error(
                'end_time',
                'Giờ kết thúc phải sau giờ bắt đầu.',
            )
        return cleaned


class AttendanceFilterForm(forms.Form):
    work_date = forms.DateField(
        required=False,
        label='Ngày làm',
        input_formats=['%Y-%m-%d'],
        widget=forms.DateInput(attrs={'type': 'date'}),
    )
    staff_id = forms.IntegerField(
        required=False,
        label='Nhân viên',
        widget=forms.Select(),
    )
    shift_id = forms.IntegerField(
        required=False,
        label='Ca làm',
        widget=forms.Select(),
    )


class AttendanceAssignForm(forms.Form):
    staff_id = forms.IntegerField(label='Nhân viên')
    shift_id = forms.IntegerField(label='Ca làm')
    work_date = forms.DateField(
        label='Ngày làm',
        input_formats=['%Y-%m-%d'],
        widget=forms.DateInput(attrs={'type': 'date'}),
    )
    note = forms.CharField(
        required=False,
        label='Ghi chú',
        widget=forms.TextInput(attrs={'placeholder': 'Tùy chọn'}),
    )
