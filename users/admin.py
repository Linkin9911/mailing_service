from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('Дополнительно', {'fields': ('role', 'is_blocked')}),
    )
    list_display = ('username', 'email', 'role', 'is_blocked', 'is_active')
    list_filter = ('role', 'is_blocked')
