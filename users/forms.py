from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm, PasswordResetForm

from .models import User


class RegisterForm(UserCreationForm):
    class Meta:
        model = User
        fields = ('username', 'email')


class LoginForm(AuthenticationForm):
    pass


class ResetPasswordForm(PasswordResetForm):
    """Форма запроса сброса пароля по email."""

    def get_users(self, email):
        # Ищем и активных, и неактивных пользователей,
        # чтобы сброс работал даже для неподтверждённых аккаунтов
        return User.objects.filter(email__iexact=email)
