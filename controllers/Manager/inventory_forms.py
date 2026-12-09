from decimal import Decimal
from django import forms
from django.core.exceptions import ValidationError


class IngredientFilterForm(forms.Form):
    keyword = forms.CharField(
        required=False,
        max_length=100,
        label='Tìm nguyên liệu',
        widget=forms.TextInput(attrs={'placeholder': 'Tên nguyên liệu, đơn vị...'}),
    )
    stock_state = forms.ChoiceField(
        required=False,
        label='Tình trạng kho',
        choices=(
            ('', 'Tất cả'),
            ('low', 'Sắp hết hàng'),
        ),
    )


class IngredientForm(forms.Form):
    ingredient_name = forms.CharField(max_length=100, label='Tên nguyên liệu')
    unit = forms.CharField(
        max_length=20,
        label='Đơn vị tính',
        widget=forms.TextInput(attrs={'placeholder': 'gram, ml, hộp, cái...'}),
    )
    stock_quantity = forms.DecimalField(
        label='Tồn kho ban đầu',
        max_digits=14,
        decimal_places=3,
        min_value=Decimal('0'),
        initial=Decimal('0'),
    )
    min_threshold = forms.DecimalField(
        label='Ngưỡng cảnh báo tối thiểu',
        max_digits=14,
        decimal_places=3,
        min_value=Decimal('0'),
        initial=Decimal('0'),
    )
    is_active = forms.BooleanField(
        required=False,
        initial=True,
        label='Đang sử dụng',
    )

    def __init__(self, *args, is_edit=False, **kwargs):
        super().__init__(*args, **kwargs)
        if is_edit:
            # Khi sửa không cho ghi đè trực tiếp tồn kho (chỉ thay đổi qua phiếu kho/bán hàng)
            self.fields['stock_quantity'].disabled = True
            self.fields['stock_quantity'].required = False
            self.fields['stock_quantity'].label = 'Tồn kho hiện tại (chỉ đọc)'

    def clean_ingredient_name(self):
        name = self.cleaned_data['ingredient_name'].strip()
        if not name:
            raise ValidationError('Vui lòng nhập tên nguyên liệu.')
        return name

    def clean_unit(self):
        unit = self.cleaned_data['unit'].strip()
        if not unit:
            raise ValidationError('Vui lòng nhập đơn vị tính.')
        return unit


class DrinkRecipeForm(forms.Form):
    product_id = forms.IntegerField(widget=forms.HiddenInput)
    size_id = forms.IntegerField(widget=forms.HiddenInput)
    ingredient_id = forms.IntegerField(label='Nguyên liệu')
    quantity_required = forms.DecimalField(
        label='Định lượng / 1 ly',
        max_digits=14,
        decimal_places=3,
        min_value=Decimal('0.001'),
    )


class ToppingRecipeForm(forms.Form):
    topping_id = forms.IntegerField(widget=forms.HiddenInput)
    ingredient_id = forms.IntegerField(label='Nguyên liệu')
    quantity_required = forms.DecimalField(
        label='Định lượng / 1 phần',
        max_digits=14,
        decimal_places=3,
        min_value=Decimal('0.001'),
    )

class StockVoucherFilterForm(forms.Form):
    voucher_type = forms.ChoiceField(
        required=False,
        label='Loại phiếu',
        choices=(
            ('', 'Tất cả loại phiếu'),
            ('IMPORT', 'Phiếu nhập kho'),
            ('WASTE', 'Phiếu xuất hủy'),
        ),
    )
    status = forms.ChoiceField(
        required=False,
        label='Trạng thái',
        choices=(
            ('', 'Tất cả trạng thái'),
            ('Nháp', 'Nháp'),
            ('Hoàn thành', 'Hoàn thành'),
            ('Đã hủy', 'Đã hủy'),
        ),
    )


class StockVoucherCreateForm(forms.Form):
    voucher_type = forms.ChoiceField(
        label='Loại phiếu',
        choices=(
            ('IMPORT', 'Nhập kho (cộng tồn)'),
            ('WASTE', 'Xuất hủy (trừ tồn)'),
        ),
    )
    note = forms.CharField(
        required=False,
        label='Ghi chú / Lý do',
        widget=forms.TextInput(attrs={'placeholder': 'VD: Nhập hàng sáng, hủy hàng hết hạn...'}),
    )


class StockVoucherDetailForm(forms.Form):
    ingredient_id = forms.IntegerField(label='Nguyên liệu')
    quantity = forms.DecimalField(
        label='Số lượng',
        max_digits=14,
        decimal_places=3,
        min_value=Decimal('0.001'),
    )
    unit_price = forms.DecimalField(
        label='Đơn giá (₫)',
        max_digits=14,
        decimal_places=2,
        min_value=Decimal('0'),
        initial=Decimal('0'),
        required=False,
    )

    def clean_unit_price(self):
        return self.cleaned_data.get('unit_price') or Decimal('0')


class StockMovementFilterForm(forms.Form):
    ingredient_id = forms.IntegerField(required=False, label='Nguyên liệu')
    movement_type = forms.ChoiceField(
        required=False,
        label='Loại biến động',
        choices=(
            ('', 'Tất cả'),
            ('IMPORT', 'Nhập kho (IMPORT)'),
            ('WASTE', 'Xuất hủy (WASTE)'),
            ('SALE', 'Bán hàng (SALE)'),
            ('ADJUSTMENT', 'Điều chỉnh (ADJUSTMENT)'),
        ),
    )