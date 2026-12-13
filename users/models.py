from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    email = models.EmailField(
        unique=True,
        verbose_name='email',
    )

    class Role(models.TextChoices):
        USER = 'user', 'Пользователь'
        MANAGER = 'manager', 'Менеджер'

    role = models.CharField(
        'Роль',
        max_length=20,
        choices=Role.choices,
        default=Role.USER,
    )
    is_blocked = models.BooleanField(
        'Заблокирован',
        default=False,
    )

    @property
    def is_manager(self):
        return self.role == self.Role.MANAGER or self.is_superuser

    def __str__(self):
        return self.username
