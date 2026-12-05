from datetime import timedelta

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone


PAYMENT_METHOD_CHOICES = (
    ('all', 'Tất cả phương thức'),
    ('Tiền mặt', 'Tiền mặt'),
    ('Chuyển khoản QR', 'Chuyển khoản QR'),
)


class RevenueFilterForm(forms.Form):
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
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        if start_date and end_date:
            if end_date < start_date:
                raise ValidationError('Ngày kết thúc phải sau hoặc bằng ngày bắt đầu.')
            if (end_date - start_date).days > 365:
                raise ValidationError('Khoảng thời gian báo cáo tối đa là 366 ngày.')
        return cleaned_data


class ApprovalDecisionForm(forms.Form):
    request_id = forms.IntegerField(widget=forms.HiddenInput)
    decision = forms.ChoiceField(
        choices=(('approve', 'Duyệt'), ('reject', 'Từ chối')),
    )
    resolution_note = forms.CharField(
        label='Ghi chú quyết định',
        required=False,
        max_length=1000,
        widget=forms.Textarea(attrs={'rows': 2}),
    )
