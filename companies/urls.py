from django.urls import path

from .views import delete_verification_file, employer_dashboard, request_verification

urlpatterns = [
    path("dashboard/", employer_dashboard, name="employer_dashboard"),
    path("request-verification/", request_verification, name="request_verification"),
    path(
        "verification-file/<int:file_id>/delete/",
        delete_verification_file,
        name="delete_verification_file",
    ),
]
