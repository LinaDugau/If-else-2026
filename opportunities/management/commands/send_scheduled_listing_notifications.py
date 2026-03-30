"""
Отправляет уведомления студентам, когда запланированная вакансия выходит на витрину.

Запускайте по cron (например раз в минуту):
  python manage.py send_scheduled_listing_notifications

Пока команда не выполнилась, карточка уже может появиться в ленте после наступления времени,
но уведомления в личном кабинете студентов появятся только после запуска.
"""

from django.core.management.base import BaseCommand
from django.utils import timezone

from applications.notifications import notify_students_about_new_opportunity
from opportunities.models import Opportunity


class Command(BaseCommand):
    help = "Отправить уведомления о вакансиях, у которых наступило время запланированной публикации"

    def handle(self, *args, **options):
        now = timezone.now()
        qs = (
            Opportunity.objects.filter(
                status=Opportunity.Status.APPROVED,
                listing_notification_sent=False,
                is_closed_by_employer=False,
                company__verified=True,
                company__owner__is_active=True,  # Исключаем заблокированных работодателей
                scheduled_publish_at__isnull=False,
                scheduled_publish_at__lte=now,
            )
            .select_related("company")
            .order_by("id")
        )
        n = 0
        for opp in qs:
            notify_students_about_new_opportunity(opp)
            n += 1
        if n:
            self.stdout.write(self.style.SUCCESS(f"Обработано вакансий: {n}"))
        else:
            self.stdout.write("Нет вакансий для уведомления.")
