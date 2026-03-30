from django.db import transaction
from django.db.models import Q

from applications.models import Application
from networking.models import StudentReferral
from opportunities.models import Opportunity

from .models import Message, MessageThread


def _sort_users(u1, u2):
    if u1.id < u2.id:
        return u1, u2
    return u2, u1


def get_or_create_employer_thread(
    *,
    student,
    employer,
    opportunity: Opportunity,
    application: Application | None = None,
    referral: StudentReferral | None = None,
) -> tuple[MessageThread, bool]:
    """Поток студент ↔ работодатель по конкретной вакансии."""
    ua, ub = _sort_users(student, employer)
    defaults = {
        "application": application,
        "student_referral": referral,
    }
    thread, created = MessageThread.objects.get_or_create(
        user_a=ua,
        user_b=ub,
        kind=MessageThread.Kind.EMPLOYER,
        opportunity=opportunity,
        defaults=defaults,
    )
    if not created:
        changed = False
        if application and thread.application_id != application.id:
            thread.application = application
            changed = True
        if referral and thread.student_referral_id != referral.id:
            thread.student_referral = referral
            changed = True
        if changed:
            thread.save(update_fields=["application", "student_referral", "updated_at"])
    return thread, created


def send_message(thread: MessageThread, sender, body: str, is_html: bool = False) -> Message:
    body = (body or "").strip()
    if not body:
        raise ValueError("empty message")
    with transaction.atomic():
        msg = Message.objects.create(thread=thread, sender=sender, body=body, is_html=is_html)
        thread.save(update_fields=["updated_at"])
    return msg


def get_or_create_contact_thread(user1, user2) -> tuple[MessageThread, bool]:
    ua, ub = _sort_users(user1, user2)
    return MessageThread.objects.get_or_create(
        user_a=ua,
        user_b=ub,
        kind=MessageThread.Kind.CONTACT,
        opportunity__isnull=True,
        defaults={},
    )


def mark_thread_read_for_user(thread: MessageThread, reader):
    Message.objects.filter(thread=thread).exclude(sender=reader).filter(is_read=False).update(
        is_read=True
    )


def unread_count_for(user) -> int:
    return (
        Message.objects.filter(
            Q(thread__user_a=user) | Q(thread__user_b=user),
            is_read=False,
        )
        .exclude(sender=user)
        .count()
    )


def threads_for_inbox(user):
    """Список потоков: работодательские всегда; контактные — только если есть сообщения."""
    from django.db.models import Count

    base = MessageThread.objects.filter(Q(user_a=user) | Q(user_b=user)).annotate(
        mc=Count("messages")
    )
    return (
        base.filter(
            Q(kind=MessageThread.Kind.EMPLOYER)
            | Q(kind=MessageThread.Kind.EMPLOYER_DIRECT)
            | Q(kind=MessageThread.Kind.CONTACT, mc__gt=0)
        )
        .select_related(
            "user_a",
            "user_b",
            "opportunity",
            "opportunity__company",
            "application",
            "student_referral",
            "student_referral__referred",
            "student_referral__referrer",
        )
        .order_by("-updated_at")
    )


def thread_has_unread(thread: MessageThread, user) -> bool:
    return (
        Message.objects.filter(thread=thread)
        .exclude(sender=user)
        .filter(is_read=False)
        .exists()
    )


def ensure_employer_for_opportunity(student, opportunity: Opportunity):
    """Возвращает пользователя-работодателя (владельца компании)."""
    return opportunity.company.owner


def get_or_create_employer_direct_thread(employer, student) -> tuple[MessageThread, bool]:
    """Личный диалог работодатель ↔ студент (без привязки к вакансии)."""
    ua, ub = _sort_users(employer, student)
    return MessageThread.objects.get_or_create(
        user_a=ua,
        user_b=ub,
        kind=MessageThread.Kind.EMPLOYER_DIRECT,
        defaults={},
    )
