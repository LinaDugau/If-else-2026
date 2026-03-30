from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
import re

from .models import Favorite, Opportunity
from .recommendations import get_personalized_recommendations, parse_skills
import json


@login_required
def recommendations_view(request):
    """
    Страница персонализированных рекомендаций
    """
    if request.user.role != 'student':
        return render(request, 'opportunities/recommendations.html', {
            'error': 'Рекомендации доступны только для студентов'
        })
    
    # Получаем персонализированные рекомендации
    recommended_opportunities = get_personalized_recommendations(request.user, 20)
    
    # Получаем избранные вакансии для JavaScript
    favorite_opportunities = []
    if request.user.is_authenticated and request.user.role == "student":
        now = timezone.now()
        favorite_opportunities = list(
            Favorite.objects.filter(
                user=request.user,
                opportunity__status=Opportunity.Status.APPROVED,
                opportunity__is_closed_by_employer=False,
                opportunity__company__owner__is_active=True,  # Исключаем заблокированных работодателей
            )
            .filter(
                Q(opportunity__scheduled_publish_at__isnull=True)
                | Q(opportunity__scheduled_publish_at__lte=now)
            )
            .values_list("opportunity_id", flat=True)
        )
    favorite_opportunities_json = json.dumps(favorite_opportunities, ensure_ascii=False)
    
    # Парсим навыки пользователя для отображения
    user_skills = parse_skills(request.user.skills) if request.user.skills else []
    
    return render(request, 'opportunities/recommendations.html', {
        'recommended_opportunities': recommended_opportunities,
        'user_skills': user_skills,
        'user_city': request.user.city,
        'favorite_opportunities': favorite_opportunities_json,
    })


@login_required
def api_recommendations(request):
    """
    API endpoint для получения ID рекомендованных вакансий
    """
    if request.user.role != 'student':
        return JsonResponse({'recommendations': []})
    
    # Получаем персонализированные рекомендации
    recommended_opportunities = get_personalized_recommendations(request.user, 50)
    
    # Возвращаем только ID и базовую информацию
    data = [{'id': opp.id} for opp in recommended_opportunities]
    
    return JsonResponse({'recommendations': data})
