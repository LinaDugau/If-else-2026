from django.db import models
from django.contrib.auth import get_user_model
from .fields import CommaSeparatedCharField
from django.conf import settings
import requests
import time


class Tag(models.Model):
    name = models.CharField(max_length=50, unique=True)

    def __str__(self) -> str:
        return self.name


class Favorite(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.CASCADE, 
        related_name="favorites"
    )
    opportunity = models.ForeignKey(
        "opportunities.Opportunity", 
        on_delete=models.CASCADE, 
        related_name="favorited_by"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ["user", "opportunity"]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.username} → {self.opportunity.title}"


class Opportunity(models.Model):
    class Type(models.TextChoices):
        INTERNSHIP = "internship", "Стажировка"
        JOB = "job", "Вакансия"
        MENTOR = "mentor", "Менторство"
        EVENT = "event", "Мероприятие"

    class Format(models.TextChoices):
        OFFICE = "office", "Офис"
        REMOTE = "remote", "Удаленно"
        HYBRID = "hybrid", "Гибрид"

    class Status(models.TextChoices):
        DRAFT = "draft", "Черновик"
        PENDING = "pending", "На проверке"
        APPROVED = "approved", "Одобрено"
        REJECTED = "rejected", "Отклонено"

    title = models.CharField(max_length=200)
    description = models.TextField()
    required_skills = CommaSeparatedCharField(max_length=500, blank=True, help_text="Необходимые навыки через запятую")

    company = models.ForeignKey(
        "companies.Company", on_delete=models.CASCADE, related_name="opportunities"
    )

    type = models.CharField(max_length=20, choices=Type.choices)
    format = models.CharField(max_length=20, choices=Format.choices)

    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100)

    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    deadline = models.DateField(null=True, blank=True)

    salary_min = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Нижняя граница зарплаты, ₽/мес (необязательно)",
    )
    salary_max = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Верхняя граница зарплаты, ₽/мес (необязательно)",
    )

    tags = models.ManyToManyField(Tag, blank=True, related_name="opportunities")
    viewed = models.BooleanField(default=False)
    
    # Поля для верификации
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    rejection_reason = models.TextField(blank=True, help_text="Причина отклонения вакансии")
    submitted_for_verification = models.BooleanField(default=False)
    is_closed_by_employer = models.BooleanField(
        default=False,
        help_text="Работодатель закрыл набор (не показывается в ленте и на карте)",
    )
    scheduled_publish_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Публикация на витрине не раньше этого момента (по часовому поясу сервера)",
    )
    listing_notification_sent = models.BooleanField(
        default=False,
        help_text="Уведомления студентам о выходе на витрину уже отправлены (в т.ч. для запланированных)",
    )

    def __str__(self) -> str:
        return self.title

    def is_scheduled_pending(self) -> bool:
        """Одобрено, но дата публикации ещё не наступила."""
        from django.utils import timezone

        if self.status != self.Status.APPROVED or not self.scheduled_publish_at:
            return False
        return self.scheduled_publish_at > timezone.now()

    def is_listed_on_site(self) -> bool:
        """Показывается на главной, карте и в поиске."""
        from django.utils import timezone

        if self.status != self.Status.APPROVED or self.is_closed_by_employer:
            return False
        if self.scheduled_publish_at and self.scheduled_publish_at > timezone.now():
            return False
        return True
    
    def get_coordinates_from_address(self):
        """Получает координаты по адресу или городу используя Nominatim API"""
        if self.latitude and self.longitude:
            return True  # Координаты уже есть
            
        # Определяем что использовать для геокодирования
        location_query = self.address if self.address.strip() else self.city
        
        if not location_query:
            return False
            
        try:
            # Используем Nominatim API (бесплатный сервис OpenStreetMap)
            url = "https://nominatim.openstreetmap.org/search"
            
            # Пробуем несколько вариантов поиска
            search_queries = [
                location_query,  # Исходный запрос
                f"{location_query}, Россия",  # С добавлением страны
                f"{location_query}, Russia",  # На английском
            ]
            
            headers = {
                'User-Agent': 'Trampoline-Platform/1.0'  # Обязательный заголовок для Nominatim
            }
            
            for query in search_queries:
                params = {
                    'q': query,
                    'format': 'json',
                    'limit': 1,
                    'addressdetails': 1,
                    'extratags': 1
                }
                
                print(f"DEBUG: Trying geocoding query: '{query}'")
                response = requests.get(url, params=params, headers=headers, timeout=10)
                
                if response.status_code == 200:
                    data = response.json()
                    if data:
                        self.latitude = float(data[0]['lat'])
                        self.longitude = float(data[0]['lon'])
                        self.save(update_fields=['latitude', 'longitude'])
                        print(f"DEBUG: Coordinates found for '{query}': {self.latitude}, {self.longitude}")
                        return True
                    else:
                        print(f"DEBUG: No coordinates found for '{query}'")
                else:
                    print(f"DEBUG: Geocoding API error for '{query}': {response.status_code}")
                
                # Небольшая пауза между запросами
                time.sleep(0.5)
                
            print(f"DEBUG: Failed to find coordinates for any variant of '{location_query}'")
            return False
                
        except Exception as e:
            print(f"DEBUG: Geocoding error: {e}")
            return False
    
    def save(self, *args, **kwargs):
        # Сначала сохраняем объект
        super().save(*args, **kwargs)
        
        # Затем пытаемся получить координаты, если их нет
        # Возвращаем результат для использования в представлениях
        if not self.latitude or not self.longitude:
            return self.get_coordinates_from_address()
        return True
    
    def get_type_display(self):
        return dict(self.Type.choices).get(self.type, self.type)
    
    def get_format_display(self):
        return dict(self.Format.choices).get(self.format, self.format)
    
    def get_status_display(self):
        return dict(self.Status.choices).get(self.status, self.status)
