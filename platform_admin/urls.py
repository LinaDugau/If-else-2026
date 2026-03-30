from django.urls import path

from . import views

urlpatterns = [
    path("admin/", views.admin_dashboard, name="admin_dashboard"),
    path("admin/verify-company/<int:company_id>/", views.verify_company, name="admin_verify_company"),
    path("admin/reject-company/<int:company_id>/", views.reject_company, name="admin_reject_company"),
    path("admin/edit-user/<int:user_id>/", views.edit_user, name="admin_edit_user"),
    path("admin/create-curator/<int:user_id>/", views.create_curator, name="admin_create_curator"),
    path("admin/delete-opportunity/<int:opportunity_id>/", views.delete_opportunity, name="admin_delete_opportunity"),
]
