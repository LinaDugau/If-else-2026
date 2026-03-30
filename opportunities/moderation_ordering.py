"""Порядок списка возможностей в кабинете куратора (/curator/): на проверке → черновик → отклонено → одобрено; внутри группы — новее выше."""

from django.db.models import Case, IntegerField, QuerySet, When

from .models import Opportunity


def annotate_status_priority(qs: QuerySet) -> QuerySet:
    priority = Case(
        When(status=Opportunity.Status.PENDING, then=0),
        When(status=Opportunity.Status.DRAFT, then=1),
        When(status=Opportunity.Status.REJECTED, then=2),
        When(status=Opportunity.Status.APPROVED, then=3),
        default=4,
        output_field=IntegerField(),
    )
    return qs.annotate(_status_priority=priority)


def order_for_moderation(qs: QuerySet) -> QuerySet:
    return annotate_status_priority(qs).order_by("_status_priority", "-created_at")
