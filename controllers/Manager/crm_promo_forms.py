from decimal import Decimal
from django import forms
from django.core.exceptions import ValidationError

from models.Manager.crm_promo_model import DISCOUNT_TYPES


class CustomerFilterForm(forms.Form):
    keyword = forms.CharField(
        required=False,
        max_length=100,
        label='Tìm kiếm',
        widget=forms.TextInput(attrs={'placeholder': 'Tên khách hàng, số điện thoại...'}),
    )


class CustomerForm(forms.Form):
    full_name = forms.CharField(max_length=100, label='Họ và tên')
    phone = forms.CharField(max_length=15, label='Số điện thoại')

    def clean_full_name(self):
        name = self.cleaned_data['full_name'].strip()
        if len(name) < 2:
            raise ValidationError('Họ tên khách hàng quá ngắn.')
        return name

    def clean_phone(self):
        phone = self.cleaned_data['phone'].strip()
        if len(phone) < 9:
            raise ValidationError('Số điện thoại không hợp lệ.')
        return phone


class PointAdjustmentForm(forms.Form):
    points_change = forms.IntegerField(
        label='Số điểm cộng / trừ',
        widget=forms.NumberInput(
            attrs={'placeholder': 'VD: 20 để cộng hoặc -10 để trừ'}
        ),
    )
    description = forms.CharField(
        max_length=255,
        label='Lý do điều chỉnh',
        widget=forms.TextInput(
            attrs={'placeholder': 'VD: Bù điểm đơn lỗi, tặng điểm sinh nhật...'}
        ),
    )

    def clean_points_change(self):
        value = self.cleaned_data['points_change']
        if value == 0:
            raise ValidationError('Số điểm điều chỉnh phải khác 0.')
        return value

    def clean_description(self):
        text = self.cleaned_data['description'].strip()
        if len(text) < 3:
            raise ValidationError('Vui lòng ghi rõ lý do điều chỉnh điểm.')
        return text


class PromotionFilterForm(forms.Form):
    state = forms.ChoiceField(
        required=False,
        label='Trạng thái',
        choices=(
            ('', 'Tất cả'),
            ('active', 'Đang bật & còn hạn'),
            ('expired', 'Đã hết hạn'),
            ('inactive', 'Đang tắt'),
        ),
    )
    keyword = forms.CharField(
        required=False,
        max_length=100,
        label='Tìm kiếm',
        widget=forms.TextInput(attrs={'placeholder': 'Mã code, tên chương trình...'}),
    )


class PromotionForm(forms.Form):
    promo_code = forms.CharField(
        max_length=30,
        label='Mã khuyến mãi (Code)',
        widget=forms.TextInput(attrs={'placeholder': 'VD: WELCOME10'}),
    )
    promo_name = forms.CharField(
        max_length=150,
        label='Tên chương trình',
        widget=forms.TextInput(attrs={'placeholder': 'VD: Giảm 10% khách hàng mới'}),
    )
    discount_type = forms.ChoiceField(
        choices=DISCOUNT_TYPES,
        label='Hình thức giảm',
        initial='FIXED',
    )
    discount_value = forms.DecimalField(
        label='Giá trị giảm (₫ hoặc %)',
        max_digits=12,
        decimal_places=0,
        min_value=Decimal('1'),
    )
    min_order_value = forms.DecimalField(
        label='Đơn tối thiểu (₫)',
        max_digits=12,
        decimal_places=0,
        min_value=Decimal('0'),
        initial=Decimal('0'),
    )
    max_discount = forms.DecimalField(
        required=False,
        label='Giảm tối đa (₫, bỏ trống nếu không giới hạn)',
        max_digits=12,
        decimal_places=0,
        min_value=Decimal('0'),
    )
    start_date = forms.DateField(
        label='Ngày bắt đầu',
        widget=forms.DateInput(attrs={'type': 'date'}),
    )
    end_date = forms.DateField(
        label='Ngày kết thúc',
        widget=forms.DateInput(attrs={'type': 'date'}),
    )
    usage_limit = forms.IntegerField(
        required=False,
        min_value=1,
        label='Giới hạn lượt dùng (bỏ trống nếu không giới hạn)',
    )
    is_active = forms.BooleanField(
        required=False,
        initial=True,
        label='Kích hoạt ngay',
    )

    def clean_promo_code(self):
        code = self.cleaned_data['promo_code'].strip().upper()
        if ' ' in code or len(code) < 3:
            raise ValidationError('Mã khuyến mãi tối thiểu 3 ký tự và không chứa dấu cách.')
        return code

    def clean_promo_name(self):
        name = self.cleaned_data['promo_name'].strip()
        if not name:
            raise ValidationError('Vui lòng nhập tên chương trình.')
        return name

    def clean(self):
        cleaned = super().clean()
        discount_type = cleaned.get('discount_type')
        discount_value = cleaned.get('discount_value')
        start_date = cleaned.get('start_date')
        end_date = cleaned.get('end_date')

        if discount_type == 'PERCENT' and discount_value is not None:
            if discount_value > Decimal('100'):
                self.add_error('discount_value', 'Giảm theo phần trăm không được vượt quá 100%.')

        if start_date and end_date and end_date < start_date:
            self.add_error('end_date', 'Ngày kết thúc phải sau hoặc bằng ngày bắt đầu.')

        return cleaned