from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from applications.moderation_notifications import (
    notify_employer_opportunity_deleted,
    notify_employer_opportunity_moderation,
)
from companies.models import Company
from opportunities.moderation_ordering import order_for_moderation
from opportunities.models import Opportunity
from users.models import User


def _is_curator(user) -> bool:
    return getattr(user, "role", None) == "curator"


def _is_lead_curator(user) -> bool:
    return _is_curator(user) and getattr(user, "is_lead_curator", False)


def _require_curator(request):
    if not request.user.is_authenticated:
        return False
    return _is_curator(request.user)


def _curator_may_moderate_user(curator, target) -> bool:
    # Суперпользователь может модерировать всех, кроме себя и других суперпользователей
    if curator.is_superuser:
        if target.id == curator.id:
            return False
        if target.is_superuser:
            return False
        return True
    
    if target.id == curator.id:
        return False
    if target.is_superuser:
        return False
    if getattr(target, "is_lead_curator", False):
        return False
    tr = getattr(target, "role", None)
    if tr == "curator":
        return _is_lead_curator(curator)
    return tr in ("student", "employer")


def _may_edit_user_profile(request, target: User) -> bool:
    """Куратор может править ЛК соискателя/работодателя; ведущий — ещё и кураторов (кроме другого ведущего)."""
    if not _require_curator(request):
        return False
    
    # Суперпользователь может редактировать всех, кроме других суперпользователей
    if request.user.is_superuser:
        if target.is_superuser and target.id != request.user.id:
            return False
        return True
    
    if target.is_superuser:
        return False
    if target.role in ("student", "employer"):
        return True
    if target.role == "curator":
        if not _is_lead_curator(request.user):
            return False
        if target.is_lead_curator and target.id != request.user.id:
            return False
        return True
    return False


@login_required
def curator_dashboard(request):
    if not _require_curator(request):
        return redirect("home")

    total_users = User.objects.count()
    students = User.objects.filter(role="student").count()
    employers = User.objects.filter(role="employer").count()
    companies = Company.objects.count()
    verified_companies = Company.objects.filter(verified=True).count()
    opportunities = Opportunity.objects.count()

    pending_companies = Company.objects.filter(
        verification_requested=True,
        verified=False,
    ).select_related("owner").prefetch_related("verification_files")

    _valid_opp_status = {c[0] for c in Opportunity.Status.choices}
    opp_status_filter = (request.GET.get("opp_status") or "").strip()
    if opp_status_filter and opp_status_filter not in _valid_opp_status:
        opp_status_filter = ""

    opp_qs = Opportunity.objects.select_related("company", "company__owner")
    recent_opportunities = order_for_moderation(opp_qs)[:200]

    opp_status_counts = {
        s: Opportunity.objects.filter(status=s).count()
        for s in _valid_opp_status
    }
    opp_total_count = Opportunity.objects.count()

    recent_qs = User.objects.order_by("-date_joined")
    if not _is_lead_curator(request.user):
        recent_qs = recent_qs.exclude(role="curator")
    recent_users = recent_qs[:20]

    context = {
        "stats": {
            "total_users": total_users,
            "students": students,
            "employers": employers,
            "companies": companies,
            "verified_companies": verified_companies,
            "opportunities": opportunities,
        },
        "pending_companies": pending_companies,
        "recent_opportunities": recent_opportunities,
        "recent_users": recent_users,
        "is_lead_curator": _is_lead_curator(request.user),
        "opp_status_filter": opp_status_filter,
        "opp_status_counts": opp_status_counts,
        "opp_total_count": opp_total_count,
    }

    return render(request, "curator/curator_dashboard.html", context)


@login_required
def verify_company(request, company_id):
    if not _require_curator(request):
        return redirect("home")

    company = get_object_or_404(Company, id=company_id)
    company.verified = True
    company.verification_requested = False
    company.verification_rejected = False
    company.save(update_fields=["verified", "verification_requested", "verification_rejected"])

    url = reverse("curator_dashboard") + "?tab=companies"
    return redirect(url)


@login_required
def reject_company(request, company_id):
    if not _require_curator(request):
        return redirect("home")

    company = get_object_or_404(Company, id=company_id)
    company.verification_requested = False
    company.verification_rejected = True
    company.rejection_reason = request.POST.get("rejection_reason", "")
    company.save(update_fields=["verification_requested", "verification_rejected", "rejection_reason"])

    url = reverse("curator_dashboard") + "?tab=companies"
    return redirect(url)


@login_required
def edit_user(request, user_id):
    if not _require_curator(request):
        return redirect("home")

    target_user = get_object_or_404(User, id=user_id)
    if not _may_edit_user_profile(request, target_user):
        messages.error(request, "Недостаточно прав для редактирования этого пользователя.")
        return redirect("curator_dashboard")

    lead = _is_lead_curator(request.user)
    company = None
    if target_user.role == "employer":
        company = Company.objects.filter(owner=target_user).first()

    if request.method == "POST":
        new_role = request.POST.get("role")
        if lead and new_role in ("student", "employer", "curator"):
            if target_user.is_lead_curator and new_role != "curator":
                messages.error(request, "Нельзя изменить роль ведущего куратора через форму.")
                return redirect("curator_edit_user", user_id=target_user.id)
            target_user.role = new_role
            if new_role != "curator":
                target_user.is_lead_curator = False
            elif target_user.id != request.user.id:
                target_user.is_lead_curator = False

        target_user.username = (request.POST.get("username") or target_user.username).strip()
        target_user.email = (request.POST.get("email") or target_user.email).strip()
        target_user.full_name = request.POST.get("full_name", target_user.full_name)
        
        # Ведущий куратор не может изменить свой статус активности
        if not (target_user.id == request.user.id and target_user.is_lead_curator):
            target_user.is_active = request.POST.get("is_active") == "on"

        if target_user.role == "student":
            target_user.university = request.POST.get("university", target_user.university)
            gy = (request.POST.get("graduation_year") or "").strip()
            if gy.isdigit():
                target_user.graduation_year = int(gy)
            elif not gy:
                target_user.graduation_year = None
            target_user.bio = request.POST.get("bio", target_user.bio)
            target_user.skills = request.POST.get("skills", target_user.skills)
            target_user.city = request.POST.get("city", target_user.city)
            target_user.profile_public = request.POST.get("profile_public") == "on"
            target_user.applications_public = request.POST.get("applications_public") == "on"

        target_user.save()

        if target_user.role == "employer":
            company = Company.objects.filter(owner=target_user).first()
            if company is None:
                company = Company(
                    owner=target_user,
                    name=(request.POST.get("company_name") or target_user.username).strip()[:200],
                )
            company.name = request.POST.get("company_name", company.name)
            company.description = request.POST.get("company_description", company.description)
            company.website = request.POST.get("company_website", company.website)
            company.city = request.POST.get("company_city", company.city)
            company.save()

        messages.success(request, "Изменения сохранены.")
        url = reverse("curator_dashboard") + "?tab=users"
        return redirect(url)

    return render(
        request,
        "curator/edit_user.html",
        {
            "target_user": target_user,
            "company": company,
            "lead": lead,
        },
    )


@login_required
def manage_opportunity(request, opportunity_id):
    if not _require_curator(request):
        return redirect("home")

    opportunity = get_object_or_404(Opportunity, id=opportunity_id)

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "approve":
            prev_status = opportunity.status
            opportunity.status = "approved"
            opportunity.submitted_for_verification = False
            opportunity.rejection_reason = ""
            opportunity.save()
            if (
                prev_status != "approved"
                and opportunity.company.verified
                and opportunity.is_listed_on_site()
            ):
                from applications.notifications import notify_students_about_new_opportunity

                notify_students_about_new_opportunity(opportunity)

        elif action == "reject":
            opportunity.status = "rejected"
            opportunity.submitted_for_verification = False
            opportunity.rejection_reason = request.POST.get("rejection_reason", "")
            opportunity.save()
            notify_employer_opportunity_moderation(
                opportunity, "rejected", opportunity.rejection_reason
            )
            messages.success(request, "Работодатель получил уведомление в личном кабинете.")

        elif action == "request_changes":
            opportunity.status = "draft"
            opportunity.submitted_for_verification = False
            opportunity.rejection_reason = ""
            opportunity.save()
            notify_employer_opportunity_moderation(opportunity, "draft")
            messages.success(request, "Работодатель получил уведомление в личном кабинете.")

        url = reverse("curator_dashboard") + "?tab=opportunities"
        return redirect(url)

    return render(request, "curator/manage_opportunity.html", {"opportunity": opportunity})


@login_required
def delete_opportunity(request, opportunity_id):
    if not _require_curator(request):
        return redirect("home")

    opportunity = get_object_or_404(Opportunity, id=opportunity_id)
    employer = opportunity.company.owner
    title = opportunity.title
    company_name = opportunity.company.name
    notify_employer_opportunity_deleted(employer, title, company_name)
    opportunity.delete()
    messages.success(request, "Возможность удалена. Работодатель получил уведомление.")

    url = reverse("curator_dashboard") + "?tab=opportunities"
    return redirect(url)


@login_required
def curator_user_search(request):
    if not _require_curator(request):
        return redirect("home")

    lead = _is_lead_curator(request.user)
    q = (request.GET.get("q") or "").strip()
    users_list = []
    
    # Показываем всех пользователей по умолчанию или фильтруем по запросу
    if len(q) >= 2:
        qs = User.objects.filter(
            Q(username__icontains=q)
            | Q(email__icontains=q)
            | Q(full_name__icontains=q)
        )
    else:
        # Показываем всех пользователей, если запрос пустой или меньше 2 символов
        qs = User.objects.all()
    
    if lead:
        qs = qs.filter(role__in=("student", "employer", "curator"))
    else:
        qs = qs.filter(role__in=("student", "employer"))
    
    users_list = list(qs.order_by("username")[:80])

    return render(
        request,
        "curator/user_search.html",
        {"q": q, "users_list": users_list, "is_lead_curator": lead},
    )


@login_required
@require_POST
def assign_curator(request, user_id: int):
    """Только ведущий куратор или суперпользователь: назначить куратором соискателя или работодателя."""
    if not (_is_lead_curator(request.user) or request.user.is_superuser):
        messages.error(request, "Назначать кураторов может только администратор платформы (ведущий куратор).")
        return redirect("curator_user_search")

    target = get_object_or_404(User, id=user_id)
    if target.role not in ("student", "employer"):
        messages.error(request, "Назначить куратором можно только соискателя или работодателя.")
        return redirect("curator_user_search")

    target.role = "curator"
    target.is_lead_curator = False
    target.save(update_fields=["role", "is_lead_curator"])
    messages.success(request, f"Пользователь «{target.username}» назначен куратором.")
    
    # Проверяем, откуда пришел запрос
    from_dashboard = request.POST.get("from_dashboard")
    if from_dashboard:
        url = reverse("curator_dashboard") + f"?tab={from_dashboard}"
        return redirect(url)
    
    back_q = (request.POST.get("back_q") or "").strip()
    url = reverse("curator_user_search")
    if back_q:
        url += "?" + urlencode({"q": back_q})
    return redirect(url)


@login_required
@require_POST
def curator_block_user(request, user_id: int):
    if not _require_curator(request):
        return redirect("home")

    target = get_object_or_404(User, id=user_id)
    if not _curator_may_moderate_user(request.user, target):
        messages.error(request, "Этого пользователя нельзя заблокировать.")
        return redirect("curator_user_search")

    target.is_active = False
    target.save(update_fields=["is_active"])
    messages.success(request, f"Пользователь «{target.username}» заблокирован.")
    
    # Проверяем, откуда пришел запрос
    from_dashboard = request.POST.get("from_dashboard")
    if from_dashboard:
        url = reverse("curator_dashboard") + f"?tab={from_dashboard}"
        return redirect(url)
    
    back_q = (request.POST.get("back_q") or "").strip()
    url = reverse("curator_user_search")
    if back_q:
        url += "?" + urlencode({"q": back_q})
    return redirect(url)


@login_required
@require_POST
def curator_unblock_user(request, user_id: int):
    if not _require_curator(request):
        return redirect("home")

    target = get_object_or_404(User, id=user_id)
    if not _curator_may_moderate_user(request.user, target):
        messages.error(request, "Недоступно.")
        return redirect("curator_user_search")

    target.is_active = True
    target.save(update_fields=["is_active"])
    messages.success(request, f"Пользователь «{target.username}» разблокирован.")
    
    # Проверяем, откуда пришел запрос
    from_dashboard = request.POST.get("from_dashboard")
    if from_dashboard:
        url = reverse("curator_dashboard") + f"?tab={from_dashboard}"
        return redirect(url)
    
    back_q = (request.POST.get("back_q") or "").strip()
    url = reverse("curator_user_search")
    if back_q:
        url += "?" + urlencode({"q": back_q})
    return redirect(url)
