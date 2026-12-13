from datetime import timedelta
from decimal import Decimal

from django import forms
from django.utils import timezone

from models.Cashier.cashier_order_model import (
    PAYMENT_METHOD_CASH,
    PAYMENT_METHOD_QR,
    PAYMENT_METHODS,
)


class PromotionApplyForm(forms.Form):
    promo_code = forms.CharField(
        label='Mã khuyến mãi',
        max_length=30,
        widget=forms.TextInput(
            attrs={
                'placeholder': 'Nhập mã khuyến mãi (VD: WELCOME10)',
                'autocomplete': 'off',
            }
        ),
        error_messages={
            'required': 'Vui lòng nhập mã khuyến mãi.',
            'max_length': 'Mã khuyến mãi tối đa 30 ký tự.',
        },
    )

    def clean_promo_code(self):
        return self.cleaned_data['promo_code'].strip().upper()


class CustomerAttachForm(forms.Form):
    phone = forms.CharField(
        label='Số điện thoại thành viên',
        max_length=15,
        widget=forms.TextInput(
            attrs={
                'placeholder': 'Nhập SĐT khách hàng...',
                'autocomplete': 'off',
                'inputmode': 'tel',
            }
        ),
        error_messages={
            'required': 'Vui lòng nhập số điện thoại khách hàng.',
        },
    )

    def clean_phone(self):
        phone = self.cleaned_data['phone'].strip()
        if not phone.isdigit() or len(phone) < 9:
            raise forms.ValidationError(
                'Số điện thoại không hợp lệ (cần từ 9 đến 15 chữ số).'
            )
        return phone


class PaymentConfirmForm(forms.Form):
    payment_method = forms.ChoiceField(
        label='Phương thức thanh toán',
        choices=PAYMENT_METHODS,
        initial=PAYMENT_METHOD_CASH,
        error_messages={
            'required': 'Vui lòng chọn phương thức thanh toán.',
            'invalid_choice': 'Phương thức thanh toán không hợp lệ.',
        },
    )
    cash_received = forms.DecimalField(
        label='Tiền khách đưa (₫)',
        required=False,
        min_value=Decimal('0'),
        max_digits=12,
        decimal_places=2,
        error_messages={
            'invalid': 'Số tiền khách đưa phải là số hợp lệ.',
            'min_value': 'Số tiền khách đưa không được âm.',
        },
    )
    transaction_ref = forms.CharField(
        label='Mã giao dịch QR (tùy chọn)',
        required=False,
        max_length=150,
        widget=forms.TextInput(
            attrs={
                'placeholder': 'Nhập mã tham chiếu giao dịch nếu có',
                'autocomplete': 'off',
            }
        ),
    )

    def clean(self):
        cleaned = super().clean()
        method = cleaned.get('payment_method')
        cash_received = cleaned.get('cash_received')

        if method == PAYMENT_METHOD_CASH and cash_received is None:
            self.add_error(
                'cash_received',
                'Vui lòng nhập số tiền khách đưa khi thanh toán tiền mặt.',
            )

        if method == PAYMENT_METHOD_QR:
            cleaned['cash_received'] = None

        return cleaned


class OrderCancelForm(forms.Form):
    reason = forms.CharField(
        label='Lý do hủy đơn',
        max_length=300,
        widget=forms.Textarea(
            attrs={
                'rows': 3,
                'placeholder': 'Nhập lý do hủy đơn (VD: Khách đổi ý, tạo nhầm món...)',
            }
        ),
        error_messages={
            'required': 'Vui lòng nhập lý do hủy đơn.',
        },
    )

    def clean_reason(self):
        reason = self.cleaned_data['reason'].strip()
        if not reason:
            raise forms.ValidationError('Vui lòng nhập lý do hủy đơn.')
        return reason


class PaymentHistoryFilterForm(forms.Form):
    start_date = forms.DateField(
        label='Từ ngày',
        required=False,
        widget=forms.DateInput(attrs={'type': 'date'}),
    )
    end_date = forms.DateField(
        label='Đến ngày',
        required=False,
        widget=forms.DateInput(attrs={'type': 'date'}),
    )
    payment_method = forms.ChoiceField(
        label='Phương thức',
        required=False,
        choices=(('', 'Tất cả phương thức'), *PAYMENT_METHODS),
    )
    keyword = forms.CharField(
        label='Tìm kiếm',
        required=False,
        max_length=100,
        widget=forms.TextInput(
            attrs={'placeholder': 'Mã đơn, SĐT, tên khách, mã KM, mã GD...'}
        ),
    )

    def __init__(self, data=None, *args, **kwargs):
        if data is None or not any(
            k in data for k in ('start_date', 'end_date', 'payment_method', 'keyword')
        ):
            today = timezone.localdate()
            data = {
                'start_date': (today - timedelta(days=6)).isoformat(),
                'end_date': today.isoformat(),
                'payment_method': '',
                'keyword': '',
            }
        super().__init__(data, *args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        start_date = cleaned.get('start_date')
        end_date = cleaned.get('end_date')
        if start_date and end_date and start_date > end_date:
            self.add_error(
                'end_date',
                'Ngày kết thúc phải lớn hơn hoặc bằng ngày bắt đầu.',
            )
        return cleaned
