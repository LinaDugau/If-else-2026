from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models


class User(AbstractUser):
    ROLE_CHOICES = [
        ("student", "Студент"),
        ("employer", "Работодатель"),
        ("curator", "Куратор"),
    ]

    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default="student")
    is_lead_curator = models.BooleanField(
        default=False,
        help_text="Ведущий куратор (администратор платформы): назначает других кураторов",
    )
    full_name = models.CharField(max_length=255, blank=True)
    university = models.CharField(max_length=255, blank=True)
    graduation_year = models.PositiveIntegerField(null=True, blank=True)
    profile_public = models.BooleanField(default=True)
    applications_public = models.BooleanField(default=True)

    # Extended profile fields
    bio = models.TextField(blank=True, help_text="О себе / резюме")
    skills = models.CharField(max_length=500, blank=True, help_text="Навыки через запятую")
    github_url = models.URLField(blank=True, help_text="Ссылка на GitHub")
    portfolio_url = models.URLField(blank=True, help_text="Ссылка на портфолио")
    linkedin_url = models.URLField(blank=True, help_text="Ссылка на LinkedIn")
    city = models.CharField(max_length=255, blank=True, help_text="Город")
    phone = models.CharField(max_length=20, blank=True, help_text="Телефон")
    
    # Аватарка
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True, help_text="Ваше фото")

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = ["email"]

    objects = UserManager()

    def save(self, *args, **kwargs):
        """Доступ к панели Django Admin (/admin/) только у суперпользователей и ведущего куратора (is_staff)."""
        update_fields = kwargs.get("update_fields")
        if self.is_superuser:
            if not self.is_staff:
                self.is_staff = True
        elif self.role == "curator":
            self.is_staff = bool(self.is_lead_curator)
        else:
            self.is_staff = False
        if update_fields is not None:
            uf = list(update_fields)
            if "is_staff" not in uf:
                uf.append("is_staff")
            kwargs["update_fields"] = uf
        super().save(*args, **kwargs)
        # Ведущий куратор без is_superuser: выдать права на модели, иначе /admin/ пустой
        if (
            self.role == "curator"
            and self.is_lead_curator
            and not self.is_superuser
            and self.is_staff
            and self.pk
        ):
            from django.contrib.auth.models import Permission

            total = Permission.objects.count()
            if total and self.user_permissions.count() < total:
                self.user_permissions.set(Permission.objects.all())

    def __str__(self) -> str:
        return self.username
