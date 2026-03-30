from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from applications.models import Application
from opportunities.models import Opportunity


@login_required
def update_application_status(request, application_id: int):
    if request.user.role != "employer":
        return redirect("home")

    company = getattr(request.user, "company", None)
    if not company:
        return redirect("home")

    application = get_object_or_404(
        Application,
        id=application_id,
        opportunity__company=company,
    )

    if request.method == "POST":
        new_status = request.POST.get("status")
        if new_status in dict(Application.STATUS_CHOICES):
            # Для всех статусов - просто обновляем (сигнал создаст уведомление)
            application.status = new_status
            application.save()
            messages.success(request, f"Статус отклика от {application.user.username} изменен на {application.get_status_display()}")
            # Возвращаемся на страницу, откуда пришли
            referer = request.META.get("HTTP_REFERER")
            if referer:
                return redirect(referer)
            # Если referer нет, перенаправляем на страницу всех откликов работодателя
            return redirect("employer_applications")

    return render(
        request,
        "applications/update_application_status.html",
        {"application": application},
    )
