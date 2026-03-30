from django.contrib import admin

from .models import Contact, FriendRequest, OpportunityShare, StudentReferral


@admin.register(OpportunityShare)
class OpportunityShareAdmin(admin.ModelAdmin):
    list_display = ("from_user", "to_user", "opportunity", "created_at")
    search_fields = ("from_user__username", "to_user__username")


@admin.register(StudentReferral)
class StudentReferralAdmin(admin.ModelAdmin):
    list_display = ("referrer", "referred", "opportunity", "created_at")
    search_fields = ("referrer__username", "referred__username", "opportunity__title")


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ("user1", "user2", "created_at")
    search_fields = ("user1__username", "user2__username")


@admin.register(FriendRequest)
class FriendRequestAdmin(admin.ModelAdmin):
    list_display = ("from_user", "to_user", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("from_user__username", "to_user__username")
