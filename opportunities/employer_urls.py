from django.urls import path

from .employer_views import opportunity_create, opportunity_edit, opportunity_toggle_closed

urlpatterns = [
    path("new/", opportunity_create, name="opportunity_create"),
    path("<int:opportunity_id>/edit/", opportunity_edit, name="opportunity_edit"),
    path(
        "<int:opportunity_id>/toggle-closed/",
        opportunity_toggle_closed,
        name="employer_opportunity_toggle_closed",
    ),
]
