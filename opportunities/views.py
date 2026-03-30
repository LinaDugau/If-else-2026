import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Prefetch, Q
from django.utils import timezone as dj_tz
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from companies.models import CompanyRating

from .filters import HomeOpportunityFilter
from .models import Favorite, Opportunity, Tag
from .recommendations import get_recommended_for_home, get_similar_opportunities
from .visibility import user_can_view_opportunity_detail


def _parse_pay_int(raw):
    if raw is None or raw == "":
        return None
    try:
        return max(0, int(raw))
    except (TypeError, ValueError):
        return None


def _salary_filter_match(opp, pay_min, pay_max):
    """Пересечение запроса пользователя [pay_min, pay_max] с вакансией.

    Для вакансии только «от X» без верхней границы нельзя считать диапазон [X, ∞),
    иначе «от 10 000» ошибочно пересекается с фильтром «от 200 000». В этом случае
    требуем, чтобы заявленный минимум вакансии попадал в запрос: pay_min ≤ X ≤ pay_max.
    """
    if pay_min is None and pay_max is None:
        return True
    if opp.salary_min is None and opp.salary_max is None:
        return False

    om, ox = opp.salary_min, opp.salary_max
    pm = pay_min if pay_min is not None else 0
    pM = pay_max if pay_max is not None else 10**12

    if om is not None and ox is None:
        return pm <= om <= pM

    if om is None and ox is not None:
        lo, hi = 0, ox
        return lo <= pM and hi >= pm

    if om is not None and ox is not None:
        lo, hi = min(om, ox), max(om, ox)
        return lo <= pM and hi >= pm

    return False


def opportunity_list(request):
    pay_min = _parse_pay_int(request.GET.get("pay_min"))
    pay_max = _parse_pay_int(request.GET.get("pay_max"))
    if pay_min is not None and pay_max is not None and pay_min > pay_max:
        pay_min, pay_max = pay_max, pay_min

    now = dj_tz.now()
    base_qs = (
        Opportunity.objects.select_related("company")
        .prefetch_related(Prefetch("tags", queryset=Tag.objects.order_by("name")))
        .filter(
            status=Opportunity.Status.APPROVED,
            is_closed_by_employer=False,
            company__owner__is_active=True,  # Исключаем заблокированных работодателей
        )
        .filter(Q(scheduled_publish_at__isnull=True) | Q(scheduled_publish_at__lte=now))
    )

    flt = HomeOpportunityFilter(request.GET, queryset=base_qs)
    qs = flt.qs.order_by("-created_at")[:500]

    type_value = request.GET.get("type") or ""
    format_value = request.GET.get("format") or ""
    tag_value = request.GET.get("tag") or ""
    city_value = request.GET.get("city") or ""

    opportunities = list(qs)
    opportunities = [o for o in opportunities if _salary_filter_match(o, pay_min, pay_max)]
    opportunities = opportunities[:200]
    
    # Получаем все существующие теги (они создаются автоматически через сигналы)
    tags = list(Tag.objects.order_by("name"))
    
    # Получаем рекомендованные вакансии только для пометки в списке
    all_recommended = list(get_recommended_for_home(request))
    recommended_ids = [opp.id for opp in all_recommended]
    
    # Сортируем список: сначала рекомендованные, потом остальные
    def sort_key(opp):
        is_recommended = opp.id in recommended_ids
        return (not is_recommended, -opp.created_at.timestamp())  # not is_recommended чтобы True (рекомендованные) были первыми
    
    opportunities.sort(key=sort_key)
    
    # Сохраняем все возможности для карты
    all_opportunities_for_map = opportunities
    
    # Пагинация для карточек
    from django.core.paginator import Paginator
    paginator = Paginator(opportunities, 10)  # 10 карточек на страницу
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)
    opportunities_for_display = page_obj.object_list

    company_ids = list({o.company_id for o in opportunities})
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
    
    # Избранное для подсветки на карте — только карточки, которые сейчас на витрине
    favorite_opportunities = []
    if request.user.is_authenticated and request.user.role == "student":
        favorite_opportunities = list(
            Favorite.objects.filter(
                user=request.user,
                opportunity__status=Opportunity.Status.APPROVED,
                opportunity__is_closed_by_employer=False,
                opportunity__company__owner__is_active=True,  # Исключаем заблокированных работодателей
            )
            .filter(
                Q(opportunity__scheduled_publish_at__isnull=True)
                | Q(opportunity__scheduled_publish_at__lte=now)
            )
            .values_list("opportunity_id", flat=True)
        )
    
    # Конвертируем в JSON для JavaScript
    favorite_opportunities_json = json.dumps(favorite_opportunities, ensure_ascii=False)
    
    # Непрочитанные уведомления (на главной блок для студента; кураторы тоже получают счётчик в шапке)
    unread_notifications = []
    if request.user.is_authenticated:
        from applications.models import Notification
        from applications.notification_views import _is_curator_notifications_user

        if _is_curator_notifications_user(request.user):
            # Базовый запрос
            unread_notifications_qs = Notification.objects.filter(user=request.user, is_read=False)
            
            # Для студентов и работодателей исключаем уведомления от заблокированных пользователей
            if request.user.role in ("student", "employer"):
                # Получаем ID вакансий от заблокированных работодателей
                blocked_opportunity_ids = list(Opportunity.objects.filter(
                    company__owner__is_active=False
                ).values_list('id', flat=True))
                
                # Исключаем уведомления, связанные с этими вакансиями
                if blocked_opportunity_ids:
                    unread_notifications_qs = unread_notifications_qs.exclude(
                        opportunity_id__in=blocked_opportunity_ids
                    )
            
            unread_notifications = list(unread_notifications_qs)
    
    # Проверяем верификацию компании работодателя
    company_verified = False
    if request.user.is_authenticated and request.user.role == 'employer':
        from companies.models import Company
        try:
            company = Company.objects.get(owner=request.user)
            company_verified = company.verified
        except Company.DoesNotExist:
            company_verified = False

    share_contacts = []
    if request.user.is_authenticated and getattr(request.user, "role", None) == "student":
        from networking.models import Contact

        cq = Contact.objects.filter(
            Q(user1=request.user) | Q(user2=request.user)
        ).select_related("user1", "user2")
        for c in cq:
            other = c.user2 if c.user1 == request.user else c.user1
            # Исключаем заблокированных пользователей
            if getattr(other, "role", None) == "student" and other.id != request.user.id and other.is_active:
                share_contacts.append(
                    {
                        "id": other.id,
                        "username": other.username,
                        "full_name": other.full_name or "",
                    }
                )
        share_contacts.sort(key=lambda x: (x["username"] or "").lower())

    items = []
    for o in all_opportunities_for_map:
        cr = company_ratings.get(o.company_id)
        entry = {
            "id": o.id,
            "title": o.title,
            "company": o.company.name,
            "company_logo": o.company.logo.url if o.company.logo else None,
            "type": o.type,
            "format": o.format,
            "city": o.city,
            "lat": o.latitude,
            "lng": o.longitude,
            "tags": [tag.name for tag in o.tags.all()],
            "deadline": o.deadline.strftime("%d.%m.%Y") if o.deadline else None,
            "salary_min": o.salary_min,
            "salary_max": o.salary_max,
        }
        if cr:
            entry["company_rating_avg"] = cr["avg"]
            entry["company_rating_count"] = cr["count"]
        items.append(entry)

    items_json = json.dumps(items, ensure_ascii=False)

    return render(
        request,
        "opportunities/home.html",
        {
            "opportunities": opportunities_for_display,
            "page_obj": page_obj,
            "tags": tags,
            "items_json": items_json,
            "type_value": type_value or "",
            "format_value": format_value or "",
            "tag_value": tag_value or "",
            "city_value": city_value or "",
            "pay_min": request.GET.get("pay_min") or "",
            "pay_max": request.GET.get("pay_max") or "",
            "recommended_ids": recommended_ids,
            "favorite_opportunities": favorite_opportunities_json,
            "unread_notifications": unread_notifications,
            "company_verified": company_verified,
            "company_ratings": company_ratings,
            "share_contacts": share_contacts,
        },
    )


def opportunity_detail(request, opportunity_id: int):
    from applications.models import Application

    opportunity = get_object_or_404(
        Opportunity.objects.select_related("company"),
        id=opportunity_id,
    )
    if not user_can_view_opportunity_detail(request, opportunity):
        raise Http404()

    already_applied = False
    can_cancel = False
    application_status = None
    favorite_opportunities_json = "[]"
    
    if request.user.is_authenticated and getattr(request.user, "role", None) == "student":
        # Проверяем только активные отклики (не отклоненные)
        application = Application.objects.filter(
            user=request.user, 
            opportunity=opportunity
        ).exclude(status='rejected').first()
        
        if application:
            already_applied = True
            application_status = application.status
            # Можно отменить только заявки со статусом 'sent' или 'viewed'
            can_cancel = application_status in ['sent', 'viewed']
        
        # Получаем избранные вакансии для студентов
        from .models import Favorite
        favorite_opportunities = Favorite.objects.filter(
            user=request.user,
            opportunity__status=Opportunity.Status.APPROVED,
            opportunity__company__owner__is_active=True,  # Исключаем заблокированных работодателей
        ).values_list("opportunity_id", flat=True)
        favorite_opportunities_json = json.dumps(list(favorite_opportunities), ensure_ascii=False)
    else:
        # Для не-студентов все равно нужно определить переменную
        favorite_opportunities = []
    
    # Получаем похожие вакансии
    similar_opportunities = get_similar_opportunities(opportunity_id, 4)

    can_rate_company = False
    if request.user.is_authenticated and getattr(request.user, "role", None) == "student":
        can_rate_company = Application.objects.filter(
            user=request.user,
            opportunity__company_id=opportunity.company_id,
            status__in=("accepted", "rejected"),
        ).exists()

    rating_row = (
        CompanyRating.objects.filter(company_id=opportunity.company_id)
        .aggregate(avg=Avg("score"), cnt=Count("id"))
    )
    company_rating = None
    if rating_row["cnt"]:
        company_rating = {
            "avg": round(rating_row["avg"], 1),
            "count": rating_row["cnt"],
        }

    user_company_rating = None
    if can_rate_company and request.user.is_authenticated and getattr(request.user, "role", None) == "student":
        r = CompanyRating.objects.filter(
            user=request.user, company_id=opportunity.company_id
        ).first()
        if r:
            user_company_rating = r.score

    map_lat = opportunity.latitude
    map_lng = opportunity.longitude
    map_ok = map_lat is not None and map_lng is not None
    map_lat_json = json.dumps(float(map_lat)) if map_ok else "null"
    map_lng_json = json.dumps(float(map_lng)) if map_ok else "null"

    can_manage_opportunities = False
    if request.user.is_authenticated and getattr(request.user, "role", None) == "employer":
        if opportunity.company.owner_id == request.user.id:
            can_manage_opportunities = bool(opportunity.company.verified)

    return render(
        request,
        "opportunities/opportunity_detail.html",
        {
            "opportunity": opportunity,
            "already_applied": already_applied,
            "can_cancel": can_cancel,
            "application_status": application_status,
            "favorite_opportunities": favorite_opportunities_json,
            "similar_opportunities": similar_opportunities,
            "company_rating": company_rating,
            "user_company_rating": user_company_rating,
            "can_rate_company": can_rate_company,
            "map_ok": map_ok,
            "map_lat_json": map_lat_json,
            "map_lng_json": map_lng_json,
            "can_manage_opportunities": can_manage_opportunities,
        },
    )


@login_required
@require_POST
def rate_company_for_opportunity(request, opportunity_id: int):
    if getattr(request.user, "role", None) != "student":
        messages.error(request, "Оценивать компании могут только соискатели.")
        return redirect("opportunity_detail", opportunity_id=opportunity_id)

    opportunity = get_object_or_404(Opportunity, id=opportunity_id)

    from applications.models import Application

    if not Application.objects.filter(
        user=request.user,
        opportunity__company_id=opportunity.company_id,
        status__in=("accepted", "rejected"),
    ).exists():
        messages.error(
            request,
            "Оценку можно поставить только после решения по вашей заявке (принят или отклонён).",
        )
        return redirect("opportunity_detail", opportunity_id=opportunity_id)
    raw = request.POST.get("score")
    try:
        score = int(raw)
    except (TypeError, ValueError):
        messages.error(request, "Укажите оценку от 1 до 5.")
        return redirect("opportunity_detail", opportunity_id=opportunity_id)

    if score < 1 or score > 5:
        messages.error(request, "Оценка должна быть от 1 до 5.")
        return redirect("opportunity_detail", opportunity_id=opportunity_id)

    CompanyRating.objects.update_or_create(
        user=request.user,
        company=opportunity.company,
        defaults={"score": score},
    )
    messages.success(request, "Спасибо, ваша оценка компании сохранена.")
    return redirect("opportunity_detail", opportunity_id=opportunity_id)
