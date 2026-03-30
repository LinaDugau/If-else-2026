from django.urls import path
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse

from .notification_views import get_notification_count, mark_notification_read, notifications_view, get_recent_notifications
from .favorite_views import get_favorites, toggle_favorite
from .student_views import student_dashboard, apply_to_opportunity
from .employer_views import employer_applications, opportunity_applications, update_application_status
from .cancel_views import cancel_application

urlpatterns = [
    path("student/", student_dashboard, name="student_dashboard"),
    path("apply/<int:opportunity_id>/", apply_to_opportunity, name="apply_to_opportunity"),
    path("cancel/<int:opportunity_id>/", cancel_application, name="cancel_application"),
    path("employer/applications/", employer_applications, name="employer_applications"),
    path("employer/opportunity/<int:opportunity_id>/applications/", opportunity_applications, name="opportunity_applications"),
    path("employer/application/<int:application_id>/update/", update_application_status, name="update_application_status"),
    path("favorites/toggle/<int:opportunity_id>/", toggle_favorite, name="toggle_favorite"),
    path("favorites/", get_favorites, name="get_favorites"),
    path("notifications/", notifications_view, name="notifications"),
    path("notifications/recent/", get_recent_notifications, name="get_recent_notifications"),
    path("notifications/mark-read/<int:notification_id>/", mark_notification_read, name="mark_notification_read"),
    path("notifications/count/", get_notification_count, name="notification_count"),
]
