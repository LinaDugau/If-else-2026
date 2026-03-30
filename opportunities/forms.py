from datetime import datetime, timedelta, timezone as dt_timezone

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Opportunity


def _parse_scheduled_instant_utc(iso_str: str):
    """Разбор ISO UTC с клиента (datetime-local → toISOString в браузере)."""
    s = (iso_str or "").strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, dt_timezone.utc)
    return dt


class OpportunityForm(forms.ModelForm):
    publish_mode = forms.ChoiceField(
        label="Публикация на витрине",
        choices=[
            ("immediate", "Сразу после сохранения (или после одобрения куратором)"),
            ("scheduled", "Запланировать публикацию"),
        ],
        initial="immediate",
        widget=forms.RadioSelect,
    )
    # Скрытое поле: момент публикации в UTC (ISO), считается в браузере по часовому поясу устройства
    scheduled_publish_at_utc = forms.CharField(required=False, widget=forms.HiddenInput())
    # Смещение local→UTC в минутах (Date.getTimezoneOffset), если ISO не дошёл — восстанавливаем UTC из naive
    scheduled_tz_offset_minutes = forms.CharField(required=False, widget=forms.HiddenInput())

    class Meta:
        model = Opportunity
        fields = (
            "title",
            "description",
            "required_skills",
            "type",
            "format",
            "address",
            "city",
            "deadline",
            "salary_min",
            "salary_max",
            "scheduled_publish_at",
        )
        widgets = {
            "description": forms.Textarea(attrs={"rows": 6}),
            "required_skills": forms.Textarea(attrs={"rows": 3, "placeholder": "Python, Django, PostgreSQL"}),
            "deadline": forms.DateInput(attrs={"type": "date"}),
            "address": forms.TextInput(attrs={"placeholder": "Город (для удаленной) или полный адрес (для офиса/гибрида)", "size": "50"}),
            "city": forms.HiddenInput(),
            "salary_min": forms.NumberInput(attrs={"class": "form-control", "min": 0, "placeholder": "Необязательно"}),
            "salary_max": forms.NumberInput(attrs={"class": "form-control", "min": 0, "placeholder": "Необязательно"}),
            "scheduled_publish_at": forms.DateTimeInput(
                attrs={"type": "datetime-local", "step": "60", "class": "form-control"},
                format="%Y-%m-%dT%H:%M",
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["scheduled_publish_at"].required = False
        # Браузеры иногда шлют секунды (2025-03-22T15:00:00) — без этого поле не парсится и дата не сохраняется
        self.fields["scheduled_publish_at"].input_formats = [
            "%Y-%m-%dT%H:%M",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
        ]

        if self.instance and self.instance.pk:
            if self.instance.address:
                self.initial["city"] = self.instance.address
            if self.instance.scheduled_publish_at:
                dt = self.instance.scheduled_publish_at
                if timezone.is_naive(dt):
                    dt = timezone.make_aware(dt, timezone.get_current_timezone())
                local = timezone.localtime(dt)
                self.initial["scheduled_publish_at"] = local.strftime("%Y-%m-%dT%H:%M")
                if self.instance.is_scheduled_pending():
                    self.initial["publish_mode"] = "scheduled"
                else:
                    self.initial["publish_mode"] = "immediate"
            else:
                self.initial["publish_mode"] = "immediate"

    def clean(self):
        cleaned_data = super().clean()
        address = cleaned_data.get("address")

        if address:
            cleaned_data["city"] = address

        sm = cleaned_data.get("salary_min")
        sx = cleaned_data.get("salary_max")
        if sm is not None and sx is not None and sm > sx:
            raise ValidationError("Минимальная зарплата не может быть больше максимальной.")

        # Режим из ChoiceField; если радио не ушло в POST (редко), восстанавливаем по сырому POST и полю даты
        mode = (cleaned_data.get("publish_mode") or "").strip()
        if mode not in ("immediate", "scheduled"):
            raw_pm = (self.data.get("publish_mode") or "").strip()
            if raw_pm in ("immediate", "scheduled"):
                mode = raw_pm
            elif (self.data.get("scheduled_publish_at") or "").strip():
                mode = "scheduled"
            else:
                mode = "immediate"
        raw_sched = cleaned_data.get("scheduled_publish_at")
        utc_raw = (self.data.get("scheduled_publish_at_utc") or "").strip()
        if mode == "scheduled":
            instant = _parse_scheduled_instant_utc(utc_raw)
            if instant is None:
                if not raw_sched:
                    raise ValidationError("Укажите дату и время публикации (без секунд).")
                # Naive из datetime-local — локальные часы устройства; UTC = naive + getTimezoneOffset() (минуты)
                off_raw = self.data.get("scheduled_tz_offset_minutes")
                if off_raw not in (None, "") and timezone.is_naive(raw_sched):
                    try:
                        offset_min = int(off_raw)
                    except (TypeError, ValueError):
                        offset_min = None
                    if offset_min is not None:
                        instant = raw_sched + timedelta(minutes=offset_min)
                        instant = timezone.make_aware(instant, dt_timezone.utc)
                if instant is None:
                    if timezone.is_naive(raw_sched):
                        raw_sched = timezone.make_aware(raw_sched, timezone.get_current_timezone())
                    instant = raw_sched
            if instant <= timezone.now():
                raise ValidationError("Выберите дату и время публикации в будущем (по времени устройства).")
            cleaned_data["scheduled_publish_at"] = instant
        else:
            cleaned_data["scheduled_publish_at"] = None

        cleaned_data["publish_mode"] = mode
        return cleaned_data
