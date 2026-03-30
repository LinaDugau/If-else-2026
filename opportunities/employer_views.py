from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
import re

from companies.models import Company

from .forms import OpportunityForm
from .models import Opportunity


def parse_skills(skills_string):
    """
    Парсит строку навыков, разделяя по запятой и слову 'или'
    Возвращает список уникальных навыков
    """
    if not skills_string:
        return []
    
    # Заменяем " или " на запятую (с пробелами вокруг)
    skills_string = re.sub(r'\s+или\s+', ',', skills_string, flags=re.IGNORECASE)
    
    # Разделяем только по запятой
    skills = [s.strip() for s in skills_string.split(',') if s.strip()]
    
    # Возвращаем уникальные навыки (case-insensitive)
    seen = set()
    unique_skills = []
    for skill in skills:
        skill_lower = skill.lower()
        if skill_lower not in seen:
            seen.add(skill_lower)
            unique_skills.append(skill)
    
    return unique_skills



def _require_employer(request):
    if not request.user.is_authenticated:
        return False
    return getattr(request.user, "role", None) == "employer"


@login_required
def opportunity_create(request):
    if not _require_employer(request):
        return HttpResponseForbidden("Only employer can access this page")

    try:
        company = Company.objects.get(owner=request.user)
    except Company.DoesNotExist:
        return redirect("employer_dashboard")

    if not company.verified:
        return redirect("employer_dashboard")

    if request.method == "POST":
        print("DEBUG: POST data:", request.POST)
        form = OpportunityForm(request.POST)
        print("DEBUG: Form data after init:", form.data)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.company = company
            # Верифицированный работодатель: карточка сразу одобрена; куратор может вернуть в черновик
            obj.status = Opportunity.Status.APPROVED
            obj.submitted_for_verification = False

            # Заполняем city из address
            if obj.address:
                obj.city = obj.address
            
            # Сбрасываем координаты для повторного геокодирования
            obj.latitude = None
            obj.longitude = None
            
            # Сохраняем и проверяем результат геокодирования
            geocoding_success = obj.save()
            form.save_m2m()
            
            # Создаем теги из навыков при создании
            if obj.required_skills:
                from .models import Tag
                skills = parse_skills(obj.required_skills)
                for skill in skills:
                    tag, created = Tag.objects.get_or_create(name=skill)
                    obj.tags.add(tag)
            
            # Показываем сообщение в зависимости от результата геокодирования
            if geocoding_success:
                messages.success(request, f'Вакансия «{obj.title}» создана и опубликована.')
            else:
                messages.warning(
                    request,
                    f'Вакансия «{obj.title}» создана, но не удалось найти координаты для адреса «{obj.address}». Проверьте адрес.',
                )
            
            return redirect("employer_dashboard")
        else:
            print("DEBUG: Form validation failed")
            print("DEBUG: Form errors:", form.errors)
            messages.error(request, "Проверьте поля формы и исправьте ошибки.")
    else:
        form = OpportunityForm()

    return render(
        request,
        "opportunities/opportunity_form.html",
        {"form": form, "mode": "create"},
    )


@login_required
def opportunity_edit(request, opportunity_id: int):
    if not _require_employer(request):
        return HttpResponseForbidden("Only employer can access this page")

    try:
        company = Company.objects.get(owner=request.user)
    except Company.DoesNotExist:
        return redirect("employer_dashboard")

    if not company.verified:
        return redirect("employer_dashboard")
    opportunity = get_object_or_404(Opportunity, id=opportunity_id, company=company)

    if request.method == "POST":
        prev_status = opportunity.status
        form = OpportunityForm(request.POST, instance=opportunity)
        if form.is_valid():
            obj = form.save(commit=False)
            # Только из черновика (после «вернуть на доработку») — снова на проверку. Отклонённые так не переотправить.
            if prev_status == Opportunity.Status.DRAFT:
                obj.status = Opportunity.Status.PENDING
                obj.submitted_for_verification = True
                obj.rejection_reason = ""

            # Заполняем city из address
            if obj.address:
                obj.city = obj.address
            
            # Сбрасываем координаты для повторного геокодирования
            obj.latitude = None
            obj.longitude = None
            
            # Сохраняем и проверяем результат геокодирования
            geocoding_success = obj.save()
            
            # Создаем теги из навыков при редактировании
            if obj.required_skills:
                from .models import Tag
                skills = parse_skills(obj.required_skills)
                for skill in skills:
                    tag, created = Tag.objects.get_or_create(name=skill)
                    obj.tags.add(tag)
            
            # Показываем сообщение в зависимости от результата геокодирования
            if geocoding_success:
                if prev_status == Opportunity.Status.DRAFT:
                    messages.success(
                        request,
                        f'Вакансия «{obj.title}» отправлена на проверку. После одобрения куратором она появится на сайте.',
                    )
                else:
                    messages.success(request, f'Вакансия «{obj.title}» успешно отредактирована!')
                return redirect("employer_dashboard")
            else:
                messages.error(request, f'Не удалось найти координаты для адреса "{obj.address}". Проверьте правильность адреса и попробуйте снова.')
                # Остаемся на странице редактирования для исправления адреса
        else:
            print("DEBUG: Form validation failed")
            print("DEBUG: Form errors:", form.errors)
            messages.error(request, "Проверьте поля формы и исправьте ошибки.")
    else:
        form = OpportunityForm(instance=opportunity)

    return render(
        request,
        "opportunities/opportunity_form.html",
        {"form": form, "mode": "edit"},
    )


@login_required
@require_POST
def opportunity_toggle_closed(request, opportunity_id: int):
    """Закрыть/открыть набор для опубликованной карточки (скрыть с главной и карты)."""
    if not _require_employer(request):
        return HttpResponseForbidden("Only employer can access this page")

    try:
        company = Company.objects.get(owner=request.user)
    except Company.DoesNotExist:
        return redirect("employer_dashboard")

    opportunity = get_object_or_404(Opportunity, id=opportunity_id, company=company)
    if opportunity.status != Opportunity.Status.APPROVED:
        messages.error(request, "Закрыть набор можно только для опубликованных карточек.")
        return redirect("employer_dashboard")
    if opportunity.is_scheduled_pending():
        messages.error(
            request,
            "Пока вакансия запланирована к публикации, закрыть набор нельзя. Дождитесь даты публикации или отмените отложенную публикацию в редактировании.",
        )
        return redirect("employer_dashboard")

    opportunity.is_closed_by_employer = not opportunity.is_closed_by_employer
    opportunity.save(update_fields=["is_closed_by_employer"])
    if opportunity.is_closed_by_employer:
        messages.success(
            request,
            f'Набор по «{opportunity.title}» закрыт: карточка скрыта с главной и карты. Откликаться нельзя.',
        )
    else:
        messages.success(
            request,
            f'Набор по «{opportunity.title}» снова открыт: карточка снова в ленте и на карте.',
        )
    return redirect("employer_dashboard")
