from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Company
from applications.models import Notification
from users.models import User


@receiver(post_save, sender=Company)
def company_verification_request(sender, instance, created, **kwargs):
    """
    Создает уведомление для кураторов при запросе на верификацию компании
    """
    # Уведомления о верификации — всем кураторам (ведущий дополнительно имеет Django Admin)
    curators = User.objects.filter(role="curator")
    
    if not created and instance.verification_requested:
        # Проверяем, был ли это повторный запрос после отклонения
        if instance.verification_rejected:
            # Повторный запрос после отклонения
            for curator in curators:
                Notification.objects.create(
                    user=curator,
                    message=f'Компания "{instance.name}" повторно подала запрос на верификацию после исправления замечаний',
                    notification_type='reverification_request',
                    company_name=instance.name
                )
                print(f"DEBUG: Created reverification notification for curator {curator.username}")
        else:
            # Первичный запрос на верификацию
            for curator in curators:
                Notification.objects.create(
                    user=curator,
                    message=f'Компания "{instance.name}" подала запрос на верификацию',
                    notification_type='verification_request',
                    company_name=instance.name
                )
                print(f"DEBUG: Created verification notification for curator {curator.username}")