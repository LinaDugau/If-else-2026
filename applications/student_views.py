from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from applications.models import Application
from opportunities.models import Opportunity
from users.forms import StudentProfileForm
from networking.models import Contact


@login_required
def student_dashboard(request):
    if request.user.role != "student":
        return redirect("home")

    if request.method == "POST":
        form = StudentProfileForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            return redirect("student_dashboard")
    else:
        form = StudentProfileForm(instance=request.user)

    applications = (
        Application.objects.filter(user=request.user)
        .select_related("opportunity", "opportunity__company")
        .order_by("-created_at")[:200]
    )
    
    # Получаем контакты студента
    outgoing = Contact.objects.filter(user1=request.user).select_related('user2')
    incoming = Contact.objects.filter(user2=request.user).select_related('user1')
    contacts = []
    for c in outgoing:
        contacts.append(c.user2)
    for c in incoming:
        contacts.append(c.user1)
    
    # Получаем непрочитанные уведомления
    unread_notifications = []
    if request.user.is_authenticated and request.user.role == 'student':
        from applications.models import Notification
        unread_notifications = list(Notification.objects.filter(user=request.user, is_read=False))

    return render(
        request,
        "applications/student_dashboard.html",
        {"applications": applications, "form": form, "unread_notifications": unread_notifications, "contacts": contacts},
    )


@login_required
def apply_to_opportunity(request, opportunity_id: int):
    if request.user.role != "student":
        return redirect("home")

    opportunity = get_object_or_404(Opportunity, id=opportunity_id)

    if opportunity.status != Opportunity.Status.APPROVED:
        messages.error(request, "Откликаться можно только на опубликованные вакансии.")
        return redirect("opportunity_detail", opportunity_id=opportunity_id)

    if not opportunity.is_listed_on_site():
        if opportunity.is_closed_by_employer:
            messages.error(request, "Набор по этой возможности закрыт работодателем.")
        elif opportunity.is_scheduled_pending():
            messages.error(request, "Публикация этой карточки запланирована позже — отклик пока недоступен.")
        else:
            messages.error(request, "Эта возможность сейчас недоступна для отклика.")
        return redirect("opportunity_detail", opportunity_id=opportunity_id)

    # Проверяем только активные отклики (не отклоненные)
    existing_applications = Application.objects.filter(
        user=request.user, 
        opportunity=opportunity
    ).exclude(status='rejected')
    
    print(f"DEBUG: Existing applications for user {request.user.username} on opportunity {opportunity.title}: {list(existing_applications.values_list('id', 'status'))}")
    
    if existing_applications.exists():
        print(f"DEBUG: User already applied, redirecting")
        return redirect("opportunity_detail", opportunity_id=opportunity_id)

    print(f"DEBUG: Creating new application for user {request.user.username} on opportunity {opportunity.title}")
    application = Application.objects.create(user=request.user, opportunity=opportunity, status="sent")

    from messaging.services import ensure_employer_for_opportunity, get_or_create_employer_thread, send_message

    employer = ensure_employer_for_opportunity(request.user, opportunity)
    if employer:
        thread, _ = get_or_create_employer_thread(
            student=request.user,
            employer=employer,
            opportunity=opportunity,
            application=application,
        )
        send_message(
            thread,
            request.user,
            f"Здравствуйте! Я откликаюсь на вакансию «{opportunity.title}».",
        )
    
    # Показываем flash сообщение и возвращаем на страницу вакансии
    from django.contrib import messages
    messages.success(request, f"Ваш отклик на вакансию \"{opportunity.title}\" успешно отправлен! Откройте «Сообщения», чтобы написать работодателю.")
    
    # Перенаправляем обратно на страницу вакансии
    return redirect("opportunity_detail", opportunity_id=opportunity_id)
