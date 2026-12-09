from datetime import timedelta
from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from models.Manager.report_approval_model import (
    APPROVAL_STATUSES,
    APPROVAL_TYPES,
)

PAYMENT_METHOD_CHOICES = (
    ('all', 'Tất cả phương thức'),
    ('Tiền mặt', 'Tiền mặt'),
    ('Chuyển khoản QR', 'Chuyển khoản QR'),
)


class ApprovalRequestForm(forms.Form):
    request_type = forms.ChoiceField(
        label='Loại yêu cầu',
        choices=[(t, t) for t in APPROVAL_TYPES],
    )
    reference_id = forms.IntegerField(
        required=False,
        min_value=1,
        label='Mã tham chiếu (nếu có)',
        widget=forms.NumberInput(
            attrs={'placeholder': 'VD: mã hóa đơn, mã phiếu nhập, mã món...'}
        ),
    )
    content = forms.CharField(
        label='Nội dung chi tiết & lý do',
        max_length=1500,
        widget=forms.Textarea(
            attrs={
                'rows': 3,
                'placeholder': 'Mô tả rõ lý do và thông tin để Chủ cửa hàng xem xét phê duyệt...',
            }
        ),
    )

    def clean_content(self):
        text = self.cleaned_data['content'].strip()
        if len(text) < 5:
            raise ValidationError('Vui lòng nhập nội dung chi tiết tối thiểu 5 ký tự.')
        return text


class ApprovalFilterForm(forms.Form):
    status = forms.ChoiceField(
        required=False,
        label='Trạng thái',
        choices=[('', 'Tất cả trạng thái')] + [(s, s) for s in APPROVAL_STATUSES],
    )
    request_type = forms.ChoiceField(
        required=False,
        label='Loại yêu cầu',
        choices=[('', 'Tất cả loại')] + [(t, t) for t in APPROVAL_TYPES],
    )


class ManagerReportFilterForm(forms.Form):
    start_date = forms.DateField(
        label='Từ ngày',
        widget=forms.DateInput(attrs={'type': 'date'}),
    )
    end_date = forms.DateField(
        label='Đến ngày',
        widget=forms.DateInput(attrs={'type': 'date'}),
    )
    payment_method = forms.ChoiceField(
        label='Phương thức thanh toán',
        choices=PAYMENT_METHOD_CHOICES,
    )

    def __init__(self, *args, **kwargs):
        today = timezone.localdate()
        initial = kwargs.pop('initial', {})
        initial.setdefault('start_date', today - timedelta(days=6))
        initial.setdefault('end_date', today)
        initial.setdefault('payment_method', 'all')
        super().__init__(*args, initial=initial, **kwargs)

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get('start_date')
        end = cleaned.get('end_date')
        if start and end:
            if end < start:
                raise ValidationError('Ngày kết thúc phải sau hoặc bằng ngày bắt đầu.')
            if (end - start).days > 365:
                raise ValidationError('Khoảng thời gian báo cáo tối đa là 366 ngày.')
        return cleaned