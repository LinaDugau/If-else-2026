from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from applications.notification_views import notifications_view, mark_notification_read

urlpatterns = [
    path("admin/", admin.site.urls),
    path("users/", include("users.urls")),
    path("employer/", include("companies.urls")),
    path("employer/dashboard/", include("applications.urls")),
    path("employer/opportunities/", include("opportunities.employer_urls")),
    path("applications/", include("applications.urls")),
    path("networking/", include("networking.urls")),
    path("messages/", include("messaging.urls")),
    path("", include("opportunities.urls")),
    path("", include("curator.urls")),
    path("notifications/", notifications_view, name="notifications"),
    path("notifications/mark-read/<int:notification_id>/", mark_notification_read, name="mark_notification_read"),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
