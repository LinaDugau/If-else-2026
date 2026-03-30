from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_POST
from django.db.models import Q
from django.utils import timezone

from applications.models import Application
from opportunities.models import Opportunity, Tag, Favorite
from users.models import User


@login_required
def get_favorites(request):
    if not request.user.is_authenticated or request.user.role != 'student':
        return JsonResponse({'favorites': []})
    
    now = timezone.now()
    favorites = list(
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
    
    # Получаем последние уведомления
    from applications.models import Notification
    recent_notifications = list(
        Notification.objects.filter(user=request.user, is_read=False)
        .order_by('-created_at')[:3]
    )
    
    return JsonResponse({
        'favorites': favorites,
        'recent_notifications': [
            {
                'id': n.id,
                'message': n.message,
                'opportunity_title': n.opportunity_title,
                'created_at': n.created_at.isoformat(),
                'is_read': n.is_read
            } for n in recent_notifications
        ]
    })


@login_required
@require_POST
def toggle_favorite(request, opportunity_id: int):
    if not request.user.is_authenticated or request.user.role != 'student':
        return JsonResponse({'error': 'Доступ запрещен'}, status=403)

    opportunity = get_object_or_404(Opportunity, id=opportunity_id)
    if opportunity.status != Opportunity.Status.APPROVED:
        return JsonResponse(
            {'error': 'Можно добавлять в избранное только опубликованные вакансии.'},
            status=400,
        )

    favorite, created = Favorite.objects.get_or_create(
        user=request.user,
        opportunity=opportunity
    )
    if not created:
        favorite.delete()
        is_favorite = False
    else:
        is_favorite = True

    return JsonResponse({
        'is_favorite': is_favorite,
        'message': 'Добавлено в избранное' if is_favorite else 'Удалено из избранного'
    })


@login_required
@require_POST
def clear_favorites(request):
    if not request.user.is_authenticated or request.user.role != 'student':
        return JsonResponse({'error': 'Доступ запрещен'}, status=403)

    Favorite.objects.filter(user=request.user).delete()
    return JsonResponse({'success': True})
