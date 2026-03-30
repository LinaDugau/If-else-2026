from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .models import Opportunity


def api_opportunities_by_ids(request):
    """Публичный список карточек по id (для гостевого избранного из localStorage)."""
    raw = request.GET.get("ids", "")
    ids = []
    for part in raw.split(","):
        part = part.strip()
        if part.isdigit():
            ids.append(int(part))
    seen = set()
    ordered = []
    for i in ids:
        if i not in seen and len(ordered) < 50:
            seen.add(i)
            ordered.append(i)
    if not ordered:
        return JsonResponse({"favorites": []})

    now = timezone.now()
    qs = (
        Opportunity.objects.filter(
            id__in=ordered,
            status=Opportunity.Status.APPROVED,
            is_closed_by_employer=False,
            company__owner__is_active=True,  # Исключаем заблокированных работодателей
        )
        .filter(Q(scheduled_publish_at__isnull=True) | Q(scheduled_publish_at__lte=now))
        .select_related("company")
        .prefetch_related("tags")
    )
    id_to_obj = {o.id: o for o in qs}
    
    # Получаем рейтинги компаний
    from django.db.models import Avg, Count
    from companies.models import CompanyRating
    company_ids = [o.company_id for o in qs]
    company_ratings = {}
    if company_ids:
        for row in (
            CompanyRating.objects.filter(company_id__in=company_ids)
            .values("company_id")
            .annotate(avg=Avg("score"), cnt=Count("id"))
        ):
            if row["cnt"] and row["avg"] is not None:
                company_ratings[row["company_id"]] = {
                    "avg": round(row["avg"], 1),
                    "count": row["cnt"],
                }
    
    data = []
    for i in ordered:
        opp = id_to_obj.get(i)
        if not opp:
            continue
        
        rating = company_ratings.get(opp.company_id)
        item = {
            "id": opp.id,
            "title": opp.title,
            "description": opp.description[:200] + "..."
            if len(opp.description) > 200
            else opp.description,
            "company": opp.company.name,
            "company_logo": opp.company.logo.url if opp.company.logo else None,
            "city": opp.city,
            "type": opp.type,
            "type_display": opp.get_type_display(),
            "format": opp.format,
            "format_display": opp.get_format_display(),
            "tags": [tag.name for tag in opp.tags.all()],
            "salary_min": opp.salary_min,
            "salary_max": opp.salary_max,
            "created_at": opp.created_at.isoformat(),
        }
        if rating:
            item["company_rating_avg"] = rating["avg"]
            item["company_rating_count"] = rating["count"]
        data.append(item)
    return JsonResponse({"favorites": data})


def api_opportunity_detail(request, opportunity_id):
    """Краткая информация о вакансии для клиентских сценариев (избранное и т.д.)."""
    now = timezone.now()
    opportunity = get_object_or_404(
        Opportunity.objects.select_related("company")
        .prefetch_related("tags")
        .filter(
            status=Opportunity.Status.APPROVED,
            is_closed_by_employer=False,
            company__owner__is_active=True,  # Исключаем заблокированных работодателей
        )
        .filter(Q(scheduled_publish_at__isnull=True) | Q(scheduled_publish_at__lte=now)),
        id=opportunity_id,
    )

    data = {
        "id": opportunity.id,
        "title": opportunity.title,
        "description": opportunity.description[:200] + "..." if len(opportunity.description) > 200 else opportunity.description,
        "company": opportunity.company.name,
        "city": opportunity.city,
        "type": opportunity.type,
        "type_display": opportunity.get_type_display(),
        "format": opportunity.format,
        "format_display": opportunity.get_format_display(),
        "tags": [tag.name for tag in opportunity.tags.all()],
        "salary_min": opportunity.salary_min,
        "salary_max": opportunity.salary_max,
    }
    
    return JsonResponse(data)
