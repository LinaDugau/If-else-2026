from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class UserAdminExt(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        (
            "Профиль",
            {
                "fields": (
                    "role",
                    "full_name",
                    "university",
                    "graduation_year",
                    "profile_public",
                    "applications_public",
                )
            },
        ),
    )

    list_display = ("username", "email", "role", "full_name", "is_staff", "is_active", "date_joined")
    list_filter = ("role", "is_staff", "is_active", "date_joined")
    search_fields = ("username", "email", "full_name")
    
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        # Обычные администраторы не видят суперпользователей
        return qs.filter(is_superuser=False)
