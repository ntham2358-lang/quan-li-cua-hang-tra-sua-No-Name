from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from models.login.role_model import ROLE_CHOICES


class StaffAccountCreationForm(forms.Form):
    full_name = forms.CharField(label='Họ và tên', max_length=100)
    phone = forms.CharField(label='Số điện thoại', max_length=15)
    email = forms.EmailField(label='Email', max_length=100, required=False)
    username = forms.CharField(
        label='Tên đăng nhập',
        max_length=50,
        help_text='Tối thiểu 3 ký tự.',
    )
    role_name = forms.ChoiceField(label='Vai trò')
    password = forms.CharField(
        label='Mật khẩu',
        strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )
    password_confirm = forms.CharField(
        label='Nhập lại mật khẩu',
        strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )

    def __init__(self, *args, can_assign_owner=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['role_name'].choices = [
            (role, label)
            for role, label in ROLE_CHOICES
            if can_assign_owner or role != 'Owner'
        ]

    def clean_full_name(self):
        full_name = self.cleaned_data['full_name'].strip()
        if not full_name:
            raise ValidationError('Vui lòng nhập họ và tên.')
        return full_name

    def clean_phone(self):
        phone = self.cleaned_data['phone'].strip()
        if not phone:
            raise ValidationError('Vui lòng nhập số điện thoại.')
        return phone

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        if len(username) < 3:
            raise ValidationError('Tên đăng nhập phải có ít nhất 3 ký tự.')
        return username

    def clean_password(self):
        password = self.cleaned_data['password']
        if len(password.encode('utf-8')) > 72:
            raise ValidationError('Mật khẩu không được vượt quá 72 byte.')
        try:
            validate_password(password)
        except ValidationError as error:
            raise ValidationError(error.messages) from error
        return password

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        password_confirm = cleaned_data.get('password_confirm')
        if password and password_confirm and password != password_confirm:
            self.add_error('password_confirm', 'Mật khẩu nhập lại không khớp.')
        return cleaned_data
