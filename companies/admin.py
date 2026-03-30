from django.contrib import admin

from .models import Company, CompanyRating, CompanyVerificationFile


@admin.register(CompanyRating)
class CompanyRatingAdmin(admin.ModelAdmin):
    list_display = ("company", "user", "score", "updated_at")
    list_filter = ("score",)
    search_fields = ("company__name", "user__username")


@admin.register(CompanyVerificationFile)
class CompanyVerificationFileAdmin(admin.ModelAdmin):
    list_display = ("company", "uploaded_at")
    list_filter = ("uploaded_at",)
    search_fields = ("company__name",)


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "verified", "verification_requested", "city")
    list_filter = ("verified", "verification_requested")
    search_fields = ("name", "city")
