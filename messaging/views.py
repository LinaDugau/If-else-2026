from django.contrib import messages as django_messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.http import Http404, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from urllib.parse import urlencode
from django.views.decorators.http import require_POST

from applications.models import Application
from companies.models import Company
from networking.models import Contact, StudentReferral

from .models import MessageThread
from .services import (
    ensure_employer_for_opportunity,
    get_or_create_contact_thread,
    get_or_create_employer_direct_thread,
    get_or_create_employer_thread,
    mark_thread_read_for_user,
    send_message,
    thread_has_unread,
    threads_for_inbox,
    unread_count_for,
)


def _require_student_or_employer(request):
    return getattr(request.user, "role", None) in ("student", "employer")


@login_required
def inbox(request):
    if not _require_student_or_employer(request):
        return HttpResponseForbidden()

    qs = threads_for_inbox(request.user)
    rows = []
    for t in qs:
        last = t.messages.order_by("-created_at").first()
        other = t.other_user(request.user)
        preview_text = last.body if last else ""
        # Remove line breaks and extra spaces for preview
        preview_text = " ".join(preview_text.split())
        if len(preview_text) > 60:
            preview_text = preview_text[:60] + "…"
        rows.append(
            {
                "thread": t,
                "other": other,
                "preview": preview_text,
                "unread": thread_has_unread(t, request.user),
                "last_at": last.created_at if last else t.created_at,
            }
        )

    return render(
        request,
        "messaging/inbox.html",
        {"rows": rows, "open_thread_id": request.GET.get("open")},
    )


@login_required
def thread_detail(request, thread_id: int):
    if not _require_student_or_employer(request):
        return HttpResponseForbidden()

    thread = get_object_or_404(
        MessageThread.objects.select_related(
            "user_a",
            "user_b",
            "opportunity",
            "opportunity__company",
            "application",
            "application__user",
            "student_referral",
            "student_referral__referred",
            "student_referral__referrer",
            "student_referral__opportunity",
        ),
        id=thread_id,
    )
    if thread.user_a_id != request.user.id and thread.user_b_id != request.user.id:
        return HttpResponseForbidden()

    if (
        request.user.role == "employer"
        and thread.kind == MessageThread.Kind.EMPLOYER
        and thread.application_id
    ):
        Application.objects.filter(id=thread.application_id, status="sent").update(status="viewed")

    mark_thread_read_for_user(thread, request.user)

    msgs = thread.messages.select_related("sender").order_by("created_at")

    application = thread.application

    # AJAX request for messenger-style interface
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return render(
            request,
            "messaging/thread_content.html",
            {
                "thread": thread,
                "other": thread.other_user(request.user),
                "messages_list": msgs,
                "application": application,
            },
        )

    return render(
        request,
        "messaging/thread.html",
        {
            "thread": thread,
            "other": thread.other_user(request.user),
            "messages_list": msgs,
            "application": application,
        },
    )


@login_required
@require_POST
def send_reply(request, thread_id: int):
    if not _require_student_or_employer(request):
        return HttpResponseForbidden()

    thread = get_object_or_404(
        MessageThread.objects.select_related("opportunity"),
        id=thread_id,
    )
    if thread.user_a_id != request.user.id and thread.user_b_id != request.user.id:
        return HttpResponseForbidden()

    body = (request.POST.get("body") or "").strip()
    if not body:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({"success": False, "error": "Введите текст сообщения."}, status=400)
        django_messages.error(request, "Введите текст сообщения.")
        return redirect("messaging_thread", thread_id=thread.id)

    other = thread.other_user(request.user)
    if not other.is_active:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({"success": False, "error": "Нельзя отправить сообщение: собеседник заблокирован."}, status=400)
        django_messages.error(request, "Нельзя отправить сообщение: собеседник заблокирован.")
        return redirect("messaging_thread", thread_id=thread.id)

    send_message(thread, request.user, body)

    if (
        request.user.role == "employer"
        and thread.student_referral_id
        and thread.opportunity_id
        and not thread.referral_vacancy_link_sent
        and thread.opportunity
    ):
        opp = thread.opportunity
        opp_url = request.build_absolute_uri(f"/opportunities/{opp.id}/")
        link_msg = f'О вакансии: «{opp.title}»\n{opp_url}'
        send_message(thread, request.user, link_msg)
        MessageThread.objects.filter(pk=thread.pk).update(referral_vacancy_link_sent=True)

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({"success": True})
    
    django_messages.success(request, "Сообщение отправлено.")
    return redirect("messaging_inbox")


@login_required
@require_POST
def delete_thread(request, thread_id: int):
    if not _require_student_or_employer(request):
        return HttpResponseForbidden()

    thread = get_object_or_404(MessageThread, id=thread_id)
    if thread.user_a_id != request.user.id and thread.user_b_id != request.user.id:
        return HttpResponseForbidden()

    thread.delete()
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({"success": True, "redirect": "/messaging/"})
    
    django_messages.success(request, "Переписка удалена.")
    return redirect("messaging_inbox")


@login_required
@require_POST
def update_application_from_thread(request, thread_id: int):
    if request.user.role != "employer":
        return HttpResponseForbidden()

    thread = get_object_or_404(MessageThread, id=thread_id)
    if thread.opportunity_id and thread.opportunity.company.owner_id != request.user.id:
        return HttpResponseForbidden()

    application = thread.application
    if not application:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({"success": False}, status=400)
        return redirect("messaging_thread", thread_id=thread.id)

    new_status = (request.POST.get("status") or "").strip()
    allowed = {"accepted", "rejected", "reserve"}
    if new_status in allowed:
        application.status = new_status
        application.save(update_fields=["status", "updated_at"])
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({"success": True, "status": application.get_status_display()})
        
        # Не показываем сообщение, просто редиректим
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({"success": False}, status=400)
    
    # Если запрос не AJAX, возвращаемся на страницу inbox вместо конкретного треда
    return redirect("messaging_inbox")


@login_required
def compose_contact(request, user_id: int):
    if request.user.role != "student":
        return HttpResponseForbidden()

    from django.contrib.auth import get_user_model

    User = get_user_model()
    other = get_object_or_404(User, id=user_id)
    if other.id == request.user.id or getattr(other, "role", None) != "student":
        return HttpResponseForbidden()

    if not other.is_active:
        django_messages.error(request, "Пользователь заблокирован.")
        return redirect("student_contacts")

    if not Contact.objects.filter(
        Q(user1=request.user, user2=other) | Q(user1=other, user2=request.user)
    ).exists():
        django_messages.error(request, "Можно писать только контактам из списка.")
        return redirect("student_contacts")

    existing = MessageThread.objects.filter(
        Q(user_a=request.user, user_b=other) | Q(user_a=other, user_b=request.user),
        kind=MessageThread.Kind.CONTACT,
        opportunity__isnull=True,
    ).first()
    if existing and existing.messages.exists():
        return redirect(f"/messages/?open={existing.id}")

    if request.method == "POST":
        body = (request.POST.get("body") or "").strip()
        if not body:
            django_messages.error(request, "Введите сообщение.")
            return redirect("messaging_compose_contact", user_id=user_id)
        with transaction.atomic():
            thread, _ = get_or_create_contact_thread(request.user, other)
            send_message(thread, request.user, body)
        return redirect(f"/messages/?open={thread.id}")

    return render(
        request,
        "messaging/compose_contact.html",
        {"other": other},
    )


def _employer_referral_prefill(request, student, referral_id):
    """Возвращает (referral|None, initial_body, id_для_скрытого_поля)."""
    if not referral_id:
        return None, "", None
    referral = StudentReferral.objects.select_related("opportunity").filter(pk=referral_id).first()
    if referral is None:
        return None, "", None
    if referral.referred_id != student.id or referral.opportunity.company.owner_id != request.user.id:
        raise Http404()
    opp_url = request.build_absolute_uri(f"/opportunities/{referral.opportunity_id}/")
    body = (
        f"{opp_url}\n\n"
        "Добрый день! Пишем вам по рекомендации. "
        "Приглашаем на техническое интервью на следующей неделе."
    )
    return referral, body, referral.pk


@login_required
def employer_compose_student(request, student_id: int):
    if request.user.role != "employer":
        return HttpResponseForbidden()

    from django.contrib.auth import get_user_model

    User = get_user_model()
    student = get_object_or_404(User, id=student_id, role="student")

    if not student.is_active:
        django_messages.error(request, "Пользователь заблокирован.")
        return redirect("employer_dashboard")

    referral_id_param = request.POST.get("student_referral_id") or request.GET.get("student_referral_id")
    referral = None
    initial_body = ""
    student_referral_pk = None
    try:
        referral, initial_body, student_referral_pk = _employer_referral_prefill(
            request, student, referral_id_param
        )
    except Http404:
        django_messages.error(request, "Рекомендация не найдена или недоступна.")
        return redirect("employer_dashboard")

    existing = MessageThread.objects.filter(
        Q(user_a=request.user, user_b=student) | Q(user_a=student, user_b=request.user),
        kind=MessageThread.Kind.EMPLOYER_DIRECT,
    ).first()
    if existing and existing.messages.exists():
        return redirect(f"/messages/?open={existing.id}")

    if request.method == "POST":
        body = (request.POST.get("body") or "").strip()
        if not body:
            django_messages.error(request, "Введите сообщение.")
            url = reverse("messaging_employer_to_student", kwargs={"student_id": student_id})
            if referral_id_param:
                url += "?" + urlencode({"student_referral_id": referral_id_param})
            return redirect(url)
        with transaction.atomic():
            thread, _ = get_or_create_employer_direct_thread(request.user, student)
            send_message(thread, request.user, body)
        return redirect(f"/messages/?open={thread.id}")

    return render(
        request,
        "messaging/compose_employer_student.html",
        {
            "student": student,
            "referral": referral,
            "initial_body": initial_body,
            "student_referral_id": student_referral_pk,
        },
    )


@login_required
def unread_api(request):
    if not request.user.is_authenticated or not _require_student_or_employer(request):
        return JsonResponse({"count": 0})
    return JsonResponse({"count": unread_count_for(request.user)})
