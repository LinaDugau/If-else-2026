from applications.models import Notification


def notify_employer_opportunity_moderation(opportunity, action: str, rejection_reason: str = "") -> None:
    """Уведомить владельца компании: action — 'draft' или 'rejected'."""
    employer = opportunity.company.owner
    title = opportunity.title
    company_name = opportunity.company.name
    if action == "rejected":
        msg = f"Куратор отклонил публикацию возможности «{title}»."
        if rejection_reason:
            msg += f" Комментарий: {rejection_reason}"
    elif action == "draft":
        msg = (
            f"Куратор перевёл возможность «{title}» в черновик: она скрыта с главной страницы и карты. "
            f"В кабинете работодателя откройте «Мои возможности» → «Редактировать», внесите правки и снова отправьте на проверку."
        )
    else:
        return
    Notification.objects.create(
        user=employer,
        message=msg,
        notification_type="info",
        opportunity_title=title,
        opportunity_id=opportunity.id,
        company_name=company_name,
    )


def notify_employer_opportunity_deleted(employer, title: str, company_name: str) -> None:
    Notification.objects.create(
        user=employer,
        message=(
            f"Возможность «{title}» удалена с платформы модератором. Она больше не отображается на сайте и в списке ваших возможностей."
        ),
        notification_type="info",
        opportunity_title=title,
        opportunity_id=None,
        company_name=company_name,
    )
