from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.db import models


class Company(models.Model):
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="company")

    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    website = models.URLField(blank=True)
    logo = models.ImageField(upload_to='company_logos/', blank=True, null=True, help_text="Логотип компании")

    verified = models.BooleanField(default=False)
    verification_requested = models.BooleanField(default=False)
    verification_rejected = models.BooleanField(default=False)
    rejection_reason = models.TextField(blank=True, help_text="Причина отклонения верификации")

    # Дополнительные поля для верификации
    corporate_email = models.EmailField(blank=True, help_text="Корпоративная почта для верификации")
    inn = models.CharField(max_length=12, blank=True, help_text="ИНН компании")
    verification_documents = models.TextField(blank=True, help_text="Ссылки на документы верификации")
    verification_notes = models.TextField(blank=True, help_text="Заметки куратора")

    city = models.CharField(max_length=100, blank=True)

    def average_rating(self):
        """Вычисляет средний рейтинг компании из всех оценок."""
        ratings = self.ratings.all()
        if not ratings:
            return None
        return round(sum(r.score for r in ratings) / len(ratings), 1)

    def __str__(self) -> str:
        return self.name


class CompanyVerificationFile(models.Model):
    """Загруженные PDF для верификации компании (работодатель)."""

    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="verification_files",
    )
    file = models.FileField(
        upload_to="company_verification/%Y/%m/",
        validators=[FileExtensionValidator(["pdf"])],
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self) -> str:
        return f"{self.company_id}: {self.file.name}"


class CompanyRating(models.Model):
    """Оценка компании соискателем (1–5). Одна оценка на пользователя и компанию."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="company_ratings",
    )
    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="ratings",
    )
    score = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ["user", "company"]

    def __str__(self) -> str:
        return f"{self.user_id} → {self.company_id}: {self.score}"
