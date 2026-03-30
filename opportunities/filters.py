"""Фильтры списка возможностей на главной (django-filter)."""

import django_filters
from django.db.models import Q

from .models import Opportunity


class HomeOpportunityFilter(django_filters.FilterSet):
    """Тип, формат, город и тег/навык — в БД; диапазон зарплаты обрабатывается во view (логика пересечения диапазонов)."""

    tag = django_filters.CharFilter(method="filter_tag_skills", label="Тег / навык")
    city = django_filters.CharFilter(field_name="city", lookup_expr="icontains", label="Город")

    class Meta:
        model = Opportunity
        fields = {
            "type": ["exact"],
            "format": ["exact"],
            "city": ["icontains"],
        }

    def filter_tag_skills(self, queryset, name, value):
        if not value or not str(value).strip():
            return queryset
        v = str(value).strip()
        return queryset.filter(
            Q(tags__name__icontains=v) | Q(required_skills__icontains=v)
        ).distinct()
