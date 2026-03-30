from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .models import Favorite, Opportunity


@login_required
def toggle_favorite(request, opportunity_id):
    """Переключить статус избранного для вакансии"""
    if request.user.role != 'student':
        return JsonResponse({'error': 'Only students can add favorites'}, status=403)
    
    opportunity = get_object_or_404(Opportunity, id=opportunity_id)
    if opportunity.status != Opportunity.Status.APPROVED:
        return JsonResponse({"error": "Можно добавлять в избранное только опубликованные вакансии."}, status=400)
    if opportunity.is_closed_by_employer:
        return JsonResponse({"error": "Набор по этой возможности закрыт."}, status=400)
    if not opportunity.is_listed_on_site():
        return JsonResponse(
            {"error": "Вакансия ещё не опубликована на витрине (например, запланирована к публикации позже)."},
            status=400,
        )

    favorite, created = Favorite.objects.get_or_create(
        user=request.user,
        opportunity=opportunity
    )
    
    if not created:
        # Если уже существует - удаляем
        favorite.delete()
        is_favorite = False
    else:
        is_favorite = True
    
    return JsonResponse({
        'is_favorite': is_favorite,
        'message': 'Added to favorites' if is_favorite else 'Removed from favorites'
    })


@login_required
def get_favorites(request):
    """Получить список избранных вакансий"""
    if request.user.role != 'student':
        return JsonResponse({'error': 'Only students can have favorites'}, status=403)
    
    now = timezone.now()
    favorites = Favorite.objects.filter(
        user=request.user,
        opportunity__status=Opportunity.Status.APPROVED,
        opportunity__is_closed_by_employer=False,
        opportunity__company__owner__is_active=True,  # Исключаем заблокированных работодателей
    ).filter(
        Q(opportunity__scheduled_publish_at__isnull=True)
        | Q(opportunity__scheduled_publish_at__lte=now)
    ).select_related('opportunity', 'opportunity__company').prefetch_related('opportunity__tags')
    
    # Получаем рейтинги компаний
    from django.db.models import Avg, Count
    from companies.models import CompanyRating
    company_ids = list(set(fav.opportunity.company_id for fav in favorites))
    company_ratings = {}
    if company_ids:
        for row in (
            CompanyRating.objects.filter(company_id__in=company_ids)
            .values("company_id")
            .annotate(avg=Avg("score"), cnt=Count("id"))
        ):
            if row["cnt"] and row["avg"] is not None:
                company_ratings[row["company_id"]] = {
                    "avg": round(row["avg"], 1),
                    "count": row["cnt"],
                }
    
    data = []
    for fav in favorites:
        opp = fav.opportunity
        rating = company_ratings.get(opp.company_id)
        item = {
            'id': opp.id,
            'title': opp.title,
            'description': opp.description[:200] + "..." if len(opp.description) > 200 else opp.description,
            'company': opp.company.name,
            'company_logo': opp.company.logo.url if opp.company.logo else None,
            'city': opp.city,
            'type': opp.type,
            'type_display': opp.get_type_display(),
            'format': opp.format,
            'format_display': opp.get_format_display(),
            'tags': [tag.name for tag in opp.tags.all()],
            'salary_min': opp.salary_min,
            'salary_max': opp.salary_max,
            'created_at': fav.created_at.isoformat()
        }
        if rating:
            item['company_rating_avg'] = rating["avg"]
            item['company_rating_count'] = rating["count"]
        data.append(item)
    
    return JsonResponse({'favorites': data})


@login_required
def clear_favorites(request):
    """Очистить все избранное"""
    if request.user.role != 'student':
        return JsonResponse({'error': 'Only students can have favorites'}, status=403)
    
    count = Favorite.objects.filter(user=request.user).delete()[0]
    
    return JsonResponse({
        'message': f'Cleared {count} favorites',
        'count': count
    })
