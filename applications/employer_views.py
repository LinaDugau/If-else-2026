from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.db.models import Count, Q
from django.contrib import messages

from companies.models import Company
from networking.models import StudentReferral
from opportunities.models import Opportunity

from .models import Application


def _require_employer(request):
    if not request.user.is_authenticated:
        return False
    return getattr(request.user, "role", None) == "employer"


@login_required
def employer_applications(request):
    if not _require_employer(request):
        return HttpResponseForbidden("Only employer can access this page")

    # Проверяем, есть ли у работодателя компания
    try:
        company = Company.objects.get(owner=request.user)
    except Company.DoesNotExist:
        # Если компании нет, перенаправляем в кабинет для создания
        return redirect('employer_dashboard')
    
    # Проверяем верификацию компании
    if not company.verified:
        return redirect('employer_dashboard')
    
    # Auto-mark opportunities as viewed when employer opens all applications page
    Opportunity.objects.filter(company=company).update(viewed=True)
    
    # Auto-mark applications as viewed when employer views them
    Application.objects.filter(opportunity__company=company, status='sent').update(status='viewed')

    status = request.GET.get("status")
    search_q = (request.GET.get("q") or "").strip()
    allowed = {s for s, _ in Application.STATUS_CHOICES}

    qs = Application.objects.filter(opportunity__company=company)
    if status and status in allowed:
        qs = qs.filter(status=status)
    else:
        # По умолчанию не показываем отклоненные отклики
        qs = qs.exclude(status="rejected")

    if search_q:
        qs = qs.filter(
            Q(user__username__icontains=search_q)
            | Q(user__full_name__icontains=search_q)
            | Q(user__email__icontains=search_q)
            | Q(user__skills__icontains=search_q)
            | Q(opportunity__title__icontains=search_q)
            | Q(opportunity__description__icontains=search_q)
            | Q(opportunity__city__icontains=search_q)
            | Q(opportunity__required_skills__icontains=search_q)
        )

    applications = (
        qs.select_related("user", "opportunity").order_by("-created_at")[:400]
    )

    return render(
        request,
        "applications/employer_applications.html",
        {
            "applications": applications,
            "status": status or "",
            "search_q": search_q,
        },
    )


@login_required
def opportunity_applications(request, opportunity_id: int):
    if request.user.role != "employer":
        return redirect("home")

    # Проверяем, есть ли у работодателя компания
    try:
        company = Company.objects.get(owner=request.user)
    except Company.DoesNotExist:
        return redirect('employer_dashboard')

    opportunity = get_object_or_404(Opportunity, id=opportunity_id, company=company)
    
    # Auto-mark as viewed when employer opens the page
    Application.objects.filter(opportunity=opportunity, status="sent").update(status="viewed")
    
    applications = (
        Application.objects.filter(opportunity=opportunity)
        .exclude(status="rejected")  # Исключаем отклоненные отклики
        .select_related("user")
        .order_by("-created_at")
    )

    referrals = (
        StudentReferral.objects.filter(opportunity=opportunity)
        .select_related("referrer", "referred")
        .order_by("-created_at")
    )

    return render(
        request,
        "applications/opportunity_applications.html",
        {
            "opportunity": opportunity,
            "applications": applications,
            "student_referrals": referrals,
        },
    )


@login_required
def update_application_status(request, application_id: int):
    if request.user.role != "employer":
        return redirect("home")

    try:
        company = Company.objects.get(owner=request.user)
    except Company.DoesNotExist:
        return redirect("employer_dashboard")

    if not company.verified:
        return redirect("employer_dashboard")

    application = get_object_or_404(
        Application,
        id=application_id,
        opportunity__company=company,
    )

    print(f"DEBUG: request.method = {request.method}")
    print(f"DEBUG: POST data = {request.POST}")
    
    if request.method == "POST":
        new_status = request.POST.get("status")
        print(f"DEBUG: new_status = {new_status}")
        
        if new_status in dict(Application.STATUS_CHOICES):
            print(f"DEBUG: Status is valid, updating...")
            application.status = new_status
            application.save()
            print(f"DEBUG: Status saved: {application.status}")
            
            messages.success(request, f"Статус отклика от {application.user.username} изменен на {application.get_status_display()}")
            print(f"DEBUG: Redirecting to employer_applications")
            return redirect("employer_applications")
        else:
            print(f"DEBUG: Invalid status: {new_status}")
    
    # Для GET запросов - показываем страницу редактирования
    print(f"DEBUG: Rendering update_application_status.html")
    return render(
        request,
        "applications/update_application_status.html",
        {"application": application},
    )
