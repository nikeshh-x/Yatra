from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from apps.accounts.models import User

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ['email', 'first_name', 'last_name', 'role', 'is_verified','is_staff']
    list_filter = ['role', 'is_verified','is_staff', 'is_superuser', 'is_active']
    search_fields = ['email', 'phone_number', 'first_name','last_name']
    ordering = ['email']

    readonly_fields = ('last_login', 'created_at', 'updated_at')

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal Info", {"fields": ("first_name", "last_name", "phone_number")}),
        ("Role & Verification", {"fields": ("role", "is_verified")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", 'groups', 'user_permissions')}),
        ("Important Dated", {"fields": ("last_login", 'created_at', 'updated_at')}),
    )

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", 'phone_number', 'password1', "password2")
        }),
    )


