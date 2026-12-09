from decimal import Decimal
from django import forms
from django.core.exceptions import ValidationError

from models.Manager.menu_model import ITEM_STATUSES


class CategoryForm(forms.Form):
    category_name = forms.CharField(max_length=100, label='Tên danh mục')
    description = forms.CharField(
        required=False,
        label='Mô tả',
        widget=forms.TextInput(attrs={'placeholder': 'Mô tả ngắn (tùy chọn)'}),
    )

    def clean_category_name(self):
        name = self.cleaned_data['category_name'].strip()
        if not name:
            raise ValidationError('Vui lòng nhập tên danh mục.')
        return name


class ProductFilterForm(forms.Form):
    category_id = forms.IntegerField(required=False, label='Danh mục')
    status = forms.ChoiceField(
        required=False,
        choices=[('', 'Tất cả trạng thái')] + [(s, s) for s in ITEM_STATUSES],
        label='Trạng thái',
    )
    keyword = forms.CharField(
        required=False,
        max_length=100,
        label='Tìm kiếm',
        widget=forms.TextInput(attrs={'placeholder': 'Tên món, mô tả...'}),
    )


class ProductForm(forms.Form):
    category_id = forms.ChoiceField(label='Danh mục')
    product_name = forms.CharField(max_length=150, label='Tên sản phẩm')
    base_price = forms.DecimalField(
        label='Giá gốc (₫)',
        max_digits=12,
        decimal_places=0,
        min_value=Decimal('0'),
    )
    status = forms.ChoiceField(
        choices=[(s, s) for s in ITEM_STATUSES],
        label='Trạng thái',
        initial='Còn hàng',
    )
    image_url = forms.URLField(
        required=False,
        max_length=500,
        label='Đường dẫn ảnh',
        widget=forms.URLInput(attrs={'placeholder': 'https://...'}),
    )
    description = forms.CharField(
        required=False,
        label='Mô tả',
        widget=forms.Textarea(attrs={'rows': 2}),
    )

    def __init__(self, *args, categories=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['category_id'].choices = [
            (str(c['category_id']), c['category_name']) for c in categories
        ]

    def clean_category_id(self):
        return int(self.cleaned_data['category_id'])

    def clean_product_name(self):
        name = self.cleaned_data['product_name'].strip()
        if not name:
            raise ValidationError('Vui lòng nhập tên sản phẩm.')
        return name


class SizeForm(forms.Form):
    size_name = forms.CharField(max_length=10, label='Tên size')
    extra_price = forms.DecimalField(
        label='Phụ thu (₫)',
        max_digits=12,
        decimal_places=0,
        min_value=Decimal('0'),
    )
    is_active = forms.BooleanField(
        required=False,
        initial=True,
        label='Đang áp dụng',
    )

    def clean_size_name(self):
        name = self.cleaned_data['size_name'].strip().upper()
        if not name:
            raise ValidationError('Vui lòng nhập tên size.')
        return name


class ToppingForm(forms.Form):
    topping_name = forms.CharField(max_length=100, label='Tên topping')
    price = forms.DecimalField(
        label='Giá bán (₫)',
        max_digits=12,
        decimal_places=0,
        min_value=Decimal('0'),
    )
    status = forms.ChoiceField(
        choices=[(s, s) for s in ITEM_STATUSES],
        label='Trạng thái',
        initial='Còn hàng',
    )

    def clean_topping_name(self):
        name = self.cleaned_data['topping_name'].strip()
        if not name:
            raise ValidationError('Vui lòng nhập tên topping.')
        return name