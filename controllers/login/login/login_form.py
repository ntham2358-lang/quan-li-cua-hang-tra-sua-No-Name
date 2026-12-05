from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

class LoginForm(forms.Form):
    username = forms.CharField(
        label='Tên đăng nhập',
        max_length=50,
        widget=forms.TextInput(attrs={'autocomplete': 'username'}),
    )
    password = forms.CharField(
        label='Mật khẩu',
        strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'current-password'}),
    )

    def clean_username(self):
        return self.cleaned_data['username'].strip()

    def clean_password(self):
        password = self.cleaned_data['password']
        if len(password.encode('utf-8')) > 72:
            raise ValidationError('Thông tin đăng nhập không hợp lệ.')
        return password
