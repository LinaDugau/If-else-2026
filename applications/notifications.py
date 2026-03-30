from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib import messages
from .models import Application, Notification


@receiver(post_save, sender=Application)
def application_status_changed(sender, instance, created, **kwargs):
    """
    Создает уведомление при изменении статуса отклика или создании нового
    """
    print(f"DEBUG: Signal triggered - created: {created}, status: {instance.status}, user: {instance.user.username}, opportunity: {instance.opportunity.title}")
    
    if created:
        # Уведомление работодателю о новом отклике
        print(f"DEBUG: Creating notification for employer {instance.opportunity.company.owner.username}")
        Notification.objects.create(
            user=instance.opportunity.company.owner,
            message=f'Новый отклик от {instance.user.get_full_name() or instance.user.username} на вакансию "{instance.opportunity.title}"',
            notification_type='new_application',
            opportunity_title=instance.opportunity.title,
            opportunity_id=instance.opportunity.id,
            company_name=instance.opportunity.company.name
        )
        print(f"DEBUG: Notification created successfully")
    else:
        # Проверяем изменение статуса для существующих заявок
        if instance.status == 'rejected':
            # Уведомление студенту об отклонении
            print(f"DEBUG: Creating rejection notification for student {instance.user.username}")
            Notification.objects.create(
                user=instance.user,
                message=f'Ваш отклик на вакансию "{instance.opportunity.title}" был отклонен работодателем. Вы можете подать заявку снова.',
                notification_type='rejection',
                opportunity_title=instance.opportunity.title,
                opportunity_id=instance.opportunity.id,
                company_name=instance.opportunity.company.name
            )
            print(f"DEBUG: Rejection notification created successfully")
        elif instance.status == 'accepted':
            # Уведомление студенту о принятии
            print(f"DEBUG: Creating acceptance notification for student {instance.user.username}")
            Notification.objects.create(
                user=instance.user,
                message=f'Поздравляем! Ваш отклик на вакансию "{instance.opportunity.title}" был принят работодателем.',
                notification_type='acceptance',
                opportunity_title=instance.opportunity.title,
                opportunity_id=instance.opportunity.id,
                company_name=instance.opportunity.company.name
            )
            print(f"DEBUG: Acceptance notification created successfully")


def get_unread_notifications(user):
    """Получает непрочитанные уведомления для пользователя"""
    return Notification.objects.filter(user=user, is_read=False)


def mark_notification_as_read(notification_id, user):
    """Помечает уведомление как прочитанное"""
    try:
        notification = Notification.objects.get(id=notification_id, user=user)
        notification.is_read = True
        notification.save()
        return True
    except Notification.DoesNotExist:
        return False


def notify_students_about_new_opportunity(opportunity):
    """Уведомляет подходящих студентов о новой вакансии"""
    from opportunities.models import Opportunity
    from users.models import User
    from opportunities.recommendations import get_personalized_recommendations

    opportunity = Opportunity.objects.filter(pk=opportunity.pk).first()
    if not opportunity or opportunity.listing_notification_sent:
        return
    if not opportunity.is_listed_on_site():
        return
    if not opportunity.company.verified:
        return

    # Получаем всех студентов
    students = User.objects.filter(role='student')
    
    for student in students:
        # Проверяем, подходит ли вакансия студенту
        recommendations = get_personalized_recommendations(student)
        
        # Если вакансия есть в рекомендациях, отправляем уведомление
        if opportunity in recommendations:
            Notification.objects.create(
                user=student,
                message=f'Новая подходящая вакансия: "{opportunity.title}" от компании {opportunity.company.name}',
                notification_type='new_opportunity',
                opportunity_title=opportunity.title,
                opportunity_id=opportunity.id,
                company_name=opportunity.company.name
            )

    Opportunity.objects.filter(pk=opportunity.pk).update(listing_notification_sent=True)
