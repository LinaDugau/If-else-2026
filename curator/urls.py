from django.urls import path

from . import views

urlpatterns = [
    path("curator/", views.curator_dashboard, name="curator_dashboard"),
    path("curator/users/", views.curator_user_search, name="curator_user_search"),
    path("curator/users/<int:user_id>/block/", views.curator_block_user, name="curator_block_user"),
    path("curator/users/<int:user_id>/unblock/", views.curator_unblock_user, name="curator_unblock_user"),
    path("curator/users/<int:user_id>/assign-curator/", views.assign_curator, name="assign_curator"),
    path("curator/verify-company/<int:company_id>/", views.verify_company, name="verify_company"),
    path("curator/reject-company/<int:company_id>/", views.reject_company, name="reject_company"),
    path("curator/edit-user/<int:user_id>/", views.edit_user, name="curator_edit_user"),
    path("curator/manage-opportunity/<int:opportunity_id>/", views.manage_opportunity, name="manage_opportunity"),
    path("curator/delete-opportunity/<int:opportunity_id>/", views.delete_opportunity, name="delete_opportunity"),
]
