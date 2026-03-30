from django.contrib import admin

from .models import Opportunity, Tag


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    search_fields = ("name",)


@admin.register(Opportunity)
class OpportunityAdmin(admin.ModelAdmin):
    list_display = ("title", "company", "type", "format", "city", "created_at")
    list_filter = ("type", "format", "city")
    search_fields = ("title", "company__name", "city")
    autocomplete_fields = ("company",)
    filter_horizontal = ("tags",)
