from django.urls import path
from django.shortcuts import render

from .api_views import api_opportunities_by_ids, api_opportunity_detail
from .favorite_views import clear_favorites, get_favorites, toggle_favorite
from .recommendation_views import api_recommendations, recommendations_view
from .views import opportunity_detail, opportunity_list, rate_company_for_opportunity

urlpatterns = [
    path("", opportunity_list, name="home"),
    path("opportunities/<int:opportunity_id>/rate-company/", rate_company_for_opportunity, name="rate_company"),
    path("opportunities/<int:opportunity_id>/", opportunity_detail, name="opportunity_detail"),
    path("api/opportunities-by-ids/", api_opportunities_by_ids, name="api_opportunities_by_ids"),
    path("api/opportunities/<int:opportunity_id>/", api_opportunity_detail, name="api_opportunity_detail"),
    path("api/recommendations/", api_recommendations, name="api_recommendations"),
    path("favorites/", lambda request: render(request, "opportunities/favorites.html"), name="favorites"),
    path("recommendations/", recommendations_view, name="recommendations"),
    path("api/favorites/toggle/<int:opportunity_id>/", toggle_favorite, name="toggle_favorite"),
    path("api/favorites/", get_favorites, name="get_favorites"),
    path("api/favorites/clear/", clear_favorites, name="clear_favorites"),
]
