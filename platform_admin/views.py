from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from applications.moderation_notifications import notify_employer_opportunity_deleted
from companies.models import Company
from opportunities.models import Opportunity
from users.models import User


def _require_admin(request):
    """Проверка что пользователь является администратором"""
    if not request.user.is_authenticated:
        return False
    return getattr(request.user, "role", None) == "admin"


def _require_curator(request):
    """Проверка что пользователь является куратором"""
    if not request.user.is_authenticated:
        return False
    return getattr(request.user, "role", None) == "curator"


@login_required
def admin_dashboard(request):
    if not _require_admin(request):
        return redirect("home")
    
    # Статистика
    total_users = User.objects.count()
    students = User.objects.filter(role="student").count()
    employers = User.objects.filter(role="employer").count()
    curators = User.objects.filter(role="curator").count()
    admins = User.objects.filter(role="admin").count()
    companies = Company.objects.count()
    verified_companies = Company.objects.filter(verified=True).count()
    opportunities = Opportunity.objects.count()
    
    # Компании для верификации
    pending_companies = Company.objects.filter(
        verification_requested=True, 
        verified=False
    ).select_related("owner")
    
    recent_opportunities = Opportunity.objects.select_related(
        "company", "company__owner"
    ).order_by("-created_at")[:20]
    
    # Последние пользователи
    recent_users = User.objects.order_by("-date_joined")[:20]
    
    context = {
        "stats": {
            "total_users": total_users,
            "students": students,
            "employers": employers,
            "curators": curators,
            "admins": admins,
            "companies": companies,
            "verified_companies": verified_companies,
            "opportunities": opportunities,
        },
        "pending_companies": pending_companies,
        "recent_opportunities": recent_opportunities,
        "recent_users": recent_users,
    }
    
    return render(request, "admin/admin_dashboard.html", context)


@login_required
def verify_company(request, company_id):
    if not _require_admin(request):
        return redirect("home")
    
    company = get_object_or_404(Company, id=company_id)
    company.verified = True
    company.verification_requested = False
    company.save(update_fields=["verified", "verification_requested"])
    
    return redirect("admin_dashboard")


@login_required
def reject_company(request, company_id):
    if not _require_admin(request):
        return redirect("home")
    
    company = get_object_or_404(Company, id=company_id)
    company.verification_requested = False
    company.save(update_fields=["verification_requested"])
    
    return redirect("admin_dashboard")


@login_required
def create_curator(request, user_id):
    if not _require_admin(request):
        return redirect("home")
    
    user = get_object_or_404(User, id=user_id)
    if user.role != "curator":
        user.role = "curator"
        user.save()
    
    return redirect("admin_dashboard")


@login_required
def edit_user(request, user_id):
    if not _require_admin(request):
        return redirect("home")
    
    user = get_object_or_404(User, id=user_id)
    
    # Запрещаем редактировать других администраторов
    if user.role == "admin" and user.id != request.user.id:
        return redirect("admin_dashboard")
    
    if request.method == "POST":
        user.username = request.POST.get("username", user.username)
        user.email = request.POST.get("email", user.email)
        user.full_name = request.POST.get("full_name", user.full_name)
        user.role = request.POST.get("role", user.role)
        user.is_active = request.POST.get("is_active") == "on"
        user.save()
        
        return redirect("admin_dashboard")
    
    return render(request, "admin/edit_user.html", {"user": user})


@login_required
def delete_opportunity(request, opportunity_id):
    if not _require_admin(request):
        return redirect("home")
    
    opportunity = get_object_or_404(Opportunity, id=opportunity_id)
    employer = opportunity.company.owner
    title = opportunity.title
    company_name = opportunity.company.name
    notify_employer_opportunity_deleted(employer, title, company_name)
    opportunity.delete()
    messages.success(request, "Возможность удалена. Работодатель получил уведомление.")

    return redirect("admin_dashboard")
