from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        USER = 'user', 'Пользователь'
        MANAGER = 'manager', 'Менеджер'

    role = models.CharField(
        max_length=10,
        choices=Role.choices,
        default=Role.USER,
        verbose_name='роль',
    )
    is_blocked = models.BooleanField(
        default=False,
        verbose_name='заблокирован',
    )
    email = models.EmailField(
        unique=True,
        verbose_name='email',
    )
