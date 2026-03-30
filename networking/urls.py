from django.urls import path

from .views import (
    accept_friend_request,
    add_friend_request,
    cancel_friend_request,
    refer_student_to_employer,
    reject_friend_request,
    remove_contact,
    share_opportunity_with_contact,
    student_contacts,
)

urlpatterns = [
    path("share-opportunity/", share_opportunity_with_contact, name="share_opportunity"),
    path("refer-student/", refer_student_to_employer, name="refer_student"),
    path("", student_contacts, name="student_contacts"),
    path("add/<int:target_user_id>/", add_friend_request, name="add_friend_request"),
    path("accept/<int:request_id>/", accept_friend_request, name="accept_friend_request"),
    path("reject/<int:request_id>/", reject_friend_request, name="reject_friend_request"),
    path("cancel/<int:request_id>/", cancel_friend_request, name="cancel_friend_request"),
    path("remove/<int:target_user_id>/", remove_contact, name="remove_contact"),
]
