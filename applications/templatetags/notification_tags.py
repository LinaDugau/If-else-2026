from django import template
from django.template.loader import render_to_string
from ..models import Notification

register = template.Library()

@register.simple_tag
def get_unread_notifications(user):
    """Получает непрочитанные уведомления для пользователя"""
    return Notification.objects.filter(user=user, is_read=False)

@register.simple_tag
def mark_notification_as_read(notification_id, user):
    """Помечает уведомление как прочитанное"""
    try:
        notification = Notification.objects.get(id=notification_id, user=user)
        notification.is_read = True
        notification.save()
        return True
    except Notification.DoesNotExist:
        return False
