from django.contrib import admin

from .models import Application


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ("user", "opportunity", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("user__username", "opportunity__title")
