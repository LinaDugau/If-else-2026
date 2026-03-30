"""Кто может видеть вакансию до публикации (модерация)."""


def user_can_view_opportunity_detail(request, opportunity) -> bool:
    """Доступ к странице карточки: витрина или превью «запланировано» для студента/гостя."""

    if user_can_view_opportunity(request, opportunity):
        return True
    
    # Студент может видеть закрытую вакансию, если он на нее откликнулся
    if request.user.is_authenticated and getattr(request.user, "role", None) == "student":
        from applications.models import Application
        if Application.objects.filter(user=request.user, opportunity=opportunity).exists():
            return True
    
    if (
        opportunity.status == opportunity.Status.APPROVED
        and opportunity.is_scheduled_pending()
    ):
        if not request.user.is_authenticated:
            return True
        role = getattr(request.user, "role", None)
        if role == "student":
            return True
    return False


def user_can_view_opportunity(request, opportunity) -> bool:
    """Публично: одобрено и на витрине (не закрыто, не «запланировано» в будущем). Владелец и куратор видят всё."""

    role = getattr(request.user, "role", None) if request.user.is_authenticated else None
    
    # Владелец компании может видеть свои вакансии даже если заблокирован
    if role == "employer" and opportunity.company.owner_id == request.user.id:
        return True
    
    # Куратор может видеть все вакансии
    if role == "curator":
        return True

    # Проверяем, что владелец компании не заблокирован (для всех остальных пользователей)
    if not opportunity.company.owner.is_active:
        return False

    if not request.user.is_authenticated:
        if opportunity.status != opportunity.Status.APPROVED:
            return False
        return opportunity.is_listed_on_site()

    if opportunity.status != opportunity.Status.APPROVED:
        return False
    return opportunity.is_listed_on_site()
