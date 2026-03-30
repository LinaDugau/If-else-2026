from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages

from applications.models import Application
from opportunities.models import Opportunity


@login_required
def cancel_application(request, opportunity_id: int):
    """Отмена отклика студента"""
    if request.user.role != "student":
        return redirect("home")

    opportunity = get_object_or_404(Opportunity, id=opportunity_id)
    
    # Находим и удаляем отклик студента
    application = get_object_or_404(
        Application, 
        user=request.user, 
        opportunity=opportunity
    )
    
    application.delete()
    messages.success(request, f"Ваш отклик на вакансию \"{opportunity.title}\" отменен.")
    
    # Перенаправляем обратно на страницу вакансии, а не на страницу откликов
    return redirect("opportunity_detail", opportunity_id=opportunity_id)
