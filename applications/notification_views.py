from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.http import JsonResponse
from applications.models import Notification


def _is_curator_notifications_user(user) -> bool:
    """Кто видит колокольчик и API уведомлений: студенты, работодатели, все кураторы."""
    return getattr(user, "role", None) in ("student", "employer", "curator")


@login_required
def notifications_view(request):
    """Страница всех уведомлений пользователя"""
    if request.user.role not in ("student", "employer", "curator"):
        return JsonResponse({"error": "Уведомления недоступны"}, status=403)
    
    # Базовый запрос уведомлений
    notifications = Notification.objects.filter(user=request.user).select_related('user')
    
    # Для студентов и работодателей исключаем уведомления от заблокированных пользователей
    if request.user.role in ("student", "employer"):
        from opportunities.models import Opportunity
        
        # Получаем ID вакансий от заблокированных работодателей
        blocked_opportunity_ids = list(Opportunity.objects.filter(
            company__owner__is_active=False
        ).values_list('id', flat=True))
        
        # Исключаем уведомления, связанные с этими вакансиями
        if blocked_opportunity_ids:
            notifications = notifications.exclude(opportunity_id__in=blocked_opportunity_ids)
    
    notifications = notifications.order_by('-created_at')
    
    # Помечаем все как прочитанные при просмотре
    if request.method == 'POST':
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return JsonResponse({'success': True})
    
    return render(request, 'applications/notifications.html', {'notifications': notifications})


@login_required
def mark_notification_read(request, notification_id):
    """Помечает уведомление как прочитанное"""
    if not _is_curator_notifications_user(request.user):
        return JsonResponse({'error': 'Доступ запрещен'}, status=403)
    
    try:
        notification = Notification.objects.get(id=notification_id, user=request.user)
        notification.is_read = True
        notification.save()
        return JsonResponse({'success': True})
    except Notification.DoesNotExist:
        return JsonResponse({'error': 'Уведомление не найдено'}, status=404)


@login_required
def get_notification_count(request):
    """Возвращает количество непрочитанных уведомлений"""
    if not request.user.is_authenticated:
        return JsonResponse({'count': 0})
    if not _is_curator_notifications_user(request.user):
        return JsonResponse({'count': 0})

    # Базовый запрос
    notifications = Notification.objects.filter(user=request.user, is_read=False)
    
    # Для студентов и работодателей исключаем уведомления от заблокированных пользователей
    if request.user.role in ("student", "employer"):
        from opportunities.models import Opportunity
        
        # Получаем ID вакансий от заблокированных работодателей
        blocked_opportunity_ids = list(Opportunity.objects.filter(
            company__owner__is_active=False
        ).values_list('id', flat=True))
        
        # Исключаем уведомления, связанные с этими вакансиями
        if blocked_opportunity_ids:
            notifications = notifications.exclude(opportunity_id__in=blocked_opportunity_ids)
    
    count = notifications.count()
    return JsonResponse({'count': count})


@login_required
def get_recent_notifications(request):
    """Возвращает последние уведомления для пользователя"""
    if not request.user.is_authenticated:
        return JsonResponse({'recent_notifications': []})
    if not _is_curator_notifications_user(request.user):
        return JsonResponse({'recent_notifications': []})

    # Базовый запрос
    notifications = Notification.objects.filter(user=request.user)
    
    # Для студентов и работодателей исключаем уведомления от заблокированных пользователей
    if request.user.role in ("student", "employer"):
        from opportunities.models import Opportunity
        
        # Получаем ID вакансий от заблокированных работодателей
        blocked_opportunity_ids = list(Opportunity.objects.filter(
            company__owner__is_active=False
        ).values_list('id', flat=True))
        
        # Исключаем уведомления, связанные с этими вакансиями
        if blocked_opportunity_ids:
            notifications = notifications.exclude(opportunity_id__in=blocked_opportunity_ids)
    
    notifications = notifications.order_by('-created_at')[:5]
    
    recent_notifications = []
    for notification in notifications:
        recent_notifications.append({
            'id': notification.id,
            'message': notification.message,
            'opportunity_title': notification.opportunity_title,
            'opportunity_id': notification.opportunity_id,
            'company_name': notification.company_name,
            'notification_type': notification.notification_type,
            'created_at': notification.created_at.strftime('%d.%m.%Y, %H:%M'),
            'is_read': notification.is_read
        })
    
    return JsonResponse({'recent_notifications': recent_notifications})
