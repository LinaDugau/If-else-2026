from django.db import models
from users.models import User

class Application(models.Model):
    STATUS_CHOICES = [
        ("sent", "Отправлен"),
        ("viewed", "Просмотрен"),
        ("accepted", "Принят"),
        ("rejected", "Отклонен"),
        ("reserve", "В резерве"),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="applications")
    opportunity = models.ForeignKey(
        "opportunities.Opportunity", on_delete=models.CASCADE, related_name="applications"
    )
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="sent")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ["user", "opportunity"]

    def __str__(self) -> str:
        return f"{self.user.username} → {self.opportunity.title}"


class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    message = models.TextField()
    notification_type = models.CharField(max_length=25, choices=[
        ('rejection', 'Отклонение отклика'),
        ('acceptance', 'Принятие отклика'),
        ('info', 'Информация'),
        ('new_application', 'Новый отклик'),
        ('verification_request', 'Запрос на верификацию'),
        ('reverification_request', 'Повторный запрос на верификацию'),
        ('new_opportunity', 'Новая подходящая вакансия'),
        ('vacancy_shared', 'Рекомендация вакансии от контакта'),
        ('student_referral', 'Рекомендация кандидата студентом'),
        ('friend_request', 'Заявка в контакты'),
        ('friend_accepted', 'Принятие заявки в контакты'),
    ])
    opportunity_title = models.CharField(max_length=200, blank=True)
    opportunity_id = models.IntegerField(blank=True, null=True)
    company_name = models.CharField(max_length=100, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.user.username}: {self.notification_type}"
