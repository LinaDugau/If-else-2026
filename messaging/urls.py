from django.urls import path

from . import views

urlpatterns = [
    path("", views.inbox, name="messaging_inbox"),
    path("thread/<int:thread_id>/", views.thread_detail, name="messaging_thread"),
    path("thread/<int:thread_id>/send/", views.send_reply, name="messaging_send"),
    path("thread/<int:thread_id>/delete/", views.delete_thread, name="messaging_delete_thread"),
    path(
        "thread/<int:thread_id>/application-status/",
        views.update_application_from_thread,
        name="messaging_application_status",
    ),
    path("contact/<int:user_id>/", views.compose_contact, name="messaging_compose_contact"),
    path(
        "employer/to-student/<int:student_id>/",
        views.employer_compose_student,
        name="messaging_employer_to_student",
    ),
    path("api/unread/", views.unread_api, name="messaging_unread_api"),
]
