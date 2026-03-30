from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.db import models
from django.urls import reverse

from applications.models import Notification
from opportunities.models import Opportunity

from .models import Contact, FriendRequest, OpportunityShare, StudentReferral


def _require_student(request):
    if not request.user.is_authenticated:
        return False
    return getattr(request.user, "role", None) == "student"


def _users_are_contacts(a, b) -> bool:
    return Contact.objects.filter(
        models.Q(user1=a, user2=b) | models.Q(user1=b, user2=a)
    ).exists()


@login_required
@require_POST
def add_friend_request(request, target_user_id: int):
    if not _require_student(request):
        return HttpResponseForbidden("Only student can send friend requests")

    if request.user.id == target_user_id:
        return HttpResponseForbidden("Cannot add yourself")

    from django.contrib.auth import get_user_model
    User = get_user_model()

    target = get_object_or_404(User, id=target_user_id)

    if not target.is_active:
        messages.error(request, "Пользователь заблокирован.")
        referer = request.META.get("HTTP_REFERER", "")
        if "tab=search" in referer:
            return redirect(f"{reverse('student_contacts')}?tab=search")
        else:
            return redirect("student_contacts")

    if getattr(target, "role", None) != "student":
        return HttpResponseForbidden("Only student profiles can be contacts")

    # Проверяем, есть ли входящая заявка от этого пользователя
    incoming_request = FriendRequest.objects.filter(
        from_user=target, 
        to_user=request.user, 
        status="pending"
    ).first()
    
    if incoming_request:
        # Если есть входящая заявка - принимаем её вместо создания новой
        incoming_request.status = "accepted"
        incoming_request.save()
        
        # Удаляем любую исходящую заявку, если она существует
        FriendRequest.objects.filter(
            from_user=request.user,
            to_user=target,
            status="pending"
        ).delete()
        
        # Создаем контакт, если его еще нет
        contact, created = Contact.objects.get_or_create(
            user1=incoming_request.from_user, 
            user2=incoming_request.to_user
        )
        
        # Отправляем уведомление о принятии заявки
        Notification.objects.create(
            user=incoming_request.from_user,
            message=f"{request.user.username} принял вашу заявку в контакты",
            notification_type="friend_accepted",
        )
        
        messages.success(request, f"Вы приняли заявку от {target.username} и теперь в контактах.")
        
        # If we came from search tab, stay there
        referer = request.META.get("HTTP_REFERER", "")
        if "tab=search" in referer:
            return redirect(f"{reverse('student_contacts')}?tab=search")
        else:
            return redirect("student_contacts")

    # Remove any previous rejected request to allow re-sending
    deleted_count, _ = FriendRequest.objects.filter(from_user=request.user, to_user=target, status="rejected").delete()
    print(f"Deleted {deleted_count} rejected requests for {request.user.username} -> {target.username}")

    # Prevent duplicate requests, but allow re-sending after rejection
    fr, created = FriendRequest.objects.get_or_create(
        from_user=request.user, to_user=target, defaults={"status": "pending"}
    )
    if not created and fr.status == "rejected":
        fr.status = "pending"
        fr.save()
        print(f"Updated rejected request to pending for {request.user.username} -> {target.username}")
    elif created:
        print(f"Created new pending request for {request.user.username} -> {target.username}")
        
        # Отправляем уведомление о новой заявке
        Notification.objects.create(
            user=target,
            message=f"{request.user.username} хочет добавить вас в контакты",
            notification_type="friend_request",
        )
    else:
        print(f"Request already exists with status {fr.status} for {request.user.username} -> {target.username}")

    # If we came from search tab, stay there
    referer = request.META.get("HTTP_REFERER", "")
    if "tab=search" in referer:
        return redirect(f"{reverse('student_contacts')}?tab=search")
    else:
        return redirect("student_contacts")


@login_required
@require_POST
def accept_friend_request(request, request_id: int):
    if not _require_student(request):
        return HttpResponseForbidden("Only student can accept friend requests")

    fr = get_object_or_404(FriendRequest, id=request_id, to_user=request.user, status="pending")
    fr.status = "accepted"
    fr.save()

    # Создаем контакт, если его еще нет
    contact, created = Contact.objects.get_or_create(user1=fr.from_user, user2=fr.to_user)
    
    # Удаляем любую встречную заявку, если она существует
    FriendRequest.objects.filter(
        from_user=request.user,
        to_user=fr.from_user,
        status="pending"
    ).delete()
    
    # Отправляем уведомление о принятии заявки
    Notification.objects.create(
        user=fr.from_user,
        message=f"{request.user.username} принял вашу заявку в контакты",
        notification_type="friend_accepted",
    )

    # If we came from the main contacts page with tab=requests, stay there
    referer = request.META.get("HTTP_REFERER", "")
    if "tab=requests" in referer:
        return redirect(f"{reverse('student_contacts')}?tab=requests")
    else:
        return redirect("student_requests")


@login_required
@require_POST
def reject_friend_request(request, request_id: int):
    if not _require_student(request):
        return HttpResponseForbidden("Only student can reject friend requests")

    fr = get_object_or_404(FriendRequest, id=request_id, to_user=request.user, status="pending")
    fr.status = "rejected"
    fr.save()

    # If we came from the main contacts page with tab=requests, stay there
    referer = request.META.get("HTTP_REFERER", "")
    if "tab=requests" in referer:
        return redirect(f"{reverse('student_contacts')}?tab=requests")
    else:
        return redirect("student_requests")


@login_required
@require_POST
def cancel_friend_request(request, request_id: int):
    if not _require_student(request):
        return HttpResponseForbidden("Only student can cancel friend requests")

    fr = get_object_or_404(FriendRequest, id=request_id, from_user=request.user, status="pending")
    fr.delete()

    return redirect(f"{reverse('student_contacts')}?tab=requests")


@login_required
@require_POST
def remove_contact(request, target_user_id: int):
    if not _require_student(request):
        return HttpResponseForbidden("Only student can remove contacts")

    from django.contrib.auth import get_user_model
    User = get_user_model()

    target = get_object_or_404(User, id=target_user_id)

    Contact.objects.filter(
        models.Q(user1=request.user, user2=target) | models.Q(user1=target, user2=request.user)
    ).delete()

    # Also delete the accepted friend request if it exists
    FriendRequest.objects.filter(
        models.Q(from_user=request.user, to_user=target) | models.Q(from_user=target, to_user=request.user),
        status="accepted"
    ).delete()

    return redirect("student_contacts")


@login_required
def student_contacts(request):
    if not _require_student(request):
        return HttpResponseForbidden("Only student can view contacts")

    tab = request.GET.get("tab", "contacts")
    search = request.GET.get("search", "").strip()
    search_results = []
    incoming = []
    outgoing = []

    # Counters for UI
    incoming_count = FriendRequest.objects.filter(to_user=request.user, status="pending").count()
    outgoing_count = FriendRequest.objects.filter(from_user=request.user, status="pending").count()
    contacts_count = Contact.objects.filter(models.Q(user1=request.user) | models.Q(user2=request.user)).count()

    if tab == "search":
        from django.contrib.auth import get_user_model
        User = get_user_model()

        qs = (
            User.objects.filter(role="student", is_active=True)  # Показываем всех студентов, включая с закрытым профилем
            .exclude(id=request.user.id)
            .exclude(role__in=["curator", "employer"])
            .exclude(is_superuser=True)
            .exclude(is_staff=True)
        )
        if search:
            qs = qs.filter(models.Q(username__icontains=search) | models.Q(full_name__icontains=search))
        qs = qs.order_by("username")[:30]

        existing_contact_ids = set(
            Contact.objects.filter(
                models.Q(user1=request.user) | models.Q(user2=request.user)
            ).values_list(
                models.F("user1"), models.F("user2")
            )
        )
        
        # Разделяем входящие и исходящие заявки
        outgoing_request_ids = set(
            FriendRequest.objects.filter(
                from_user=request.user, status="pending"
            ).values_list("to_user", flat=True)
        )
        incoming_request_ids = set(
            FriendRequest.objects.filter(
                to_user=request.user, status="pending"
            ).values_list("from_user", flat=True)
        )
        
        # Also consider accepted friend requests as contacts
        accepted_request_ids = set(
            FriendRequest.objects.filter(
                models.Q(from_user=request.user) | models.Q(to_user=request.user), status="accepted"
            ).values_list(
                models.F("from_user"), models.F("to_user")
            )
        )
        for u in qs:
            is_contact = (
                (request.user.id, u.id) in existing_contact_ids
                or (u.id, request.user.id) in existing_contact_ids
                or (request.user.id, u.id) in accepted_request_ids
                or (u.id, request.user.id) in accepted_request_ids
            )
            has_outgoing_request = u.id in outgoing_request_ids
            has_incoming_request = u.id in incoming_request_ids
            search_results.append({
                "user": u, 
                "is_contact": is_contact, 
                "has_outgoing_request": has_outgoing_request,
                "has_incoming_request": has_incoming_request
            })
    elif tab == "requests":
        incoming = (
            FriendRequest.objects.filter(to_user=request.user, status="pending")
            .select_related("from_user")
            .order_by("-created_at")
        )
        outgoing = (
            FriendRequest.objects.filter(from_user=request.user, status="pending")
            .select_related("to_user")
            .order_by("-created_at")
        )
    else: # contacts
        contacts = Contact.objects.filter(
            models.Q(user1=request.user) | models.Q(user2=request.user)
        ).select_related("user1", "user2")

        others = []
        for c in contacts:
            other = c.user2 if c.user1 == request.user else c.user1
            others.append({"user": other, "created_at": c.created_at})

        # Also include users with accepted friend requests (in case Contact table is out of sync)
        accepted_requests = FriendRequest.objects.filter(
            models.Q(from_user=request.user) | models.Q(to_user=request.user), status="accepted"
        ).select_related("from_user", "to_user")
        for fr in accepted_requests:
            other = fr.to_user if fr.from_user == request.user else fr.from_user
            # Avoid duplicates if already in contacts list
            if not any(item["user"].id == other.id for item in others):
                others.append({"user": other, "created_at": fr.created_at})

    context = {
        "tab": tab,
        "search": search,
        "search_results": search_results,
        "incoming": incoming,
        "outgoing": outgoing,
        "incoming_count": incoming_count,
        "outgoing_count": outgoing_count,
        "contacts_count": contacts_count,
    }
    if tab == "contacts":
        context["contacts"] = others

    return render(request, "networking/student_contacts.html", context)


@login_required
@require_POST
def share_opportunity_with_contact(request):
    if not _require_student(request):
        return HttpResponseForbidden("Только для соискателей")

    opportunity_id = request.POST.get("opportunity_id")
    to_user_id = request.POST.get("to_user_id")
    msg = (request.POST.get("message") or "").strip()[:500]

    if not opportunity_id or not to_user_id:
        messages.error(request, "Укажите контакта и вакансию.")
        return redirect(request.META.get("HTTP_REFERER", "/"))

    from django.contrib.auth import get_user_model

    User = get_user_model()
    opportunity = get_object_or_404(Opportunity, id=opportunity_id)
    if opportunity.status != Opportunity.Status.APPROVED:
        messages.error(request, "Рекомендовать можно только опубликованные вакансии.")
        return redirect(request.META.get("HTTP_REFERER", "/"))
    if opportunity.is_closed_by_employer:
        messages.error(request, "Набор по этой возможности закрыт.")
        return redirect(request.META.get("HTTP_REFERER", "/"))
    if not opportunity.is_listed_on_site():
        messages.error(request, "Карточка ещё не на витрине (запланирована позже).")
        return redirect(request.META.get("HTTP_REFERER", "/"))

    to_user = get_object_or_404(User, id=to_user_id)

    if not to_user.is_active:
        messages.error(request, "Пользователь заблокирован.")
        return redirect(request.META.get("HTTP_REFERER", "/"))

    if to_user.id == request.user.id:
        messages.error(request, "Нельзя отправить рекомендацию самому себе.")
        return redirect(request.META.get("HTTP_REFERER", "/"))

    if getattr(to_user, "role", None) != "student":
        messages.error(request, "Рекомендовать вакансию можно только студентам из контактов.")
        return redirect(request.META.get("HTTP_REFERER", "/"))

    if not _users_are_contacts(request.user, to_user):
        messages.error(request, "Пользователь не в ваших контактах.")
        return redirect(request.META.get("HTTP_REFERER", "/"))

    try:
        OpportunityShare.objects.create(
            from_user=request.user,
            to_user=to_user,
            opportunity=opportunity,
            message=msg,
        )
    except IntegrityError:
        messages.warning(request, "Вы уже отправляли эту вакансию этому контакту.")
        return redirect(request.META.get("HTTP_REFERER", "/"))

    text = (
        f"{request.user.username} рекомендует вам вакансию «{opportunity.title}» "
        f"({opportunity.company.name})"
    )
    if msg:
        text += f". Комментарий: {msg}"

    Notification.objects.create(
        user=to_user,
        message=text,
        notification_type="vacancy_shared",
        opportunity_title=opportunity.title,
        opportunity_id=opportunity.id,
        company_name=opportunity.company.name,
    )

    from messaging.services import get_or_create_contact_thread, send_message
    from django.utils.html import escape

    thread, _ = get_or_create_contact_thread(request.user, to_user)
    link = request.build_absolute_uri(f"/opportunities/{opportunity.id}/")
    chat_body = f'<a href="{link}">{escape(opportunity.title)}</a>'
    if msg:
        chat_body += f"<br>{escape(msg)}"
    send_message(thread, request.user, chat_body, is_html=True)

    messages.success(request, f"Контакт {to_user.username} получил уведомление и сообщение в чате.")
    return redirect(request.META.get("HTTP_REFERER", "/"))


@login_required
@require_POST
def refer_student_to_employer(request):
    if not _require_student(request):
        return HttpResponseForbidden("Только для соискателей")

    opportunity_id = request.POST.get("opportunity_id")
    referred_id = request.POST.get("referred_user_id")
    note = (request.POST.get("note") or "").strip()[:500]

    if not opportunity_id or not referred_id:
        messages.error(request, "Укажите вакансию и студента.")
        return redirect(request.META.get("HTTP_REFERER", "/"))

    from django.contrib.auth import get_user_model

    User = get_user_model()
    opportunity = get_object_or_404(Opportunity, id=opportunity_id)
    if opportunity.status != Opportunity.Status.APPROVED:
        messages.error(request, "Рекомендовать можно только опубликованные вакансии.")
        return redirect(request.META.get("HTTP_REFERER", "/"))
    if opportunity.is_closed_by_employer:
        messages.error(request, "Набор по этой возможности закрыт.")
        return redirect(request.META.get("HTTP_REFERER", "/"))
    if not opportunity.is_listed_on_site():
        messages.error(request, "Карточка ещё не на витрине (запланирована позже).")
        return redirect(request.META.get("HTTP_REFERER", "/"))

    referred = get_object_or_404(User, id=referred_id)

    if not referred.is_active:
        messages.error(request, "Пользователь заблокирован.")
        return redirect(request.META.get("HTTP_REFERER", "/"))

    if referred.id == request.user.id:
        messages.error(request, "Нельзя рекомендовать самого себя.")
        return redirect(request.META.get("HTTP_REFERER", "/"))

    if getattr(referred, "role", None) != "student":
        messages.error(request, "Можно рекомендовать только других соискателей.")
        return redirect(request.META.get("HTTP_REFERER", "/"))

    if not _users_are_contacts(request.user, referred):
        messages.error(request, "Рекомендовать можно только пользователей из контактов.")
        return redirect(request.META.get("HTTP_REFERER", "/"))

    employer = opportunity.company.owner
    if employer is None:
        messages.error(request, "У компании нет владельца в системе.")
        return redirect(request.META.get("HTTP_REFERER", "/"))

    if not employer.is_active:
        messages.error(request, "Работодатель заблокирован.")
        return redirect(request.META.get("HTTP_REFERER", "/"))

    try:
        ref = StudentReferral.objects.create(
            referrer=request.user,
            referred=referred,
            opportunity=opportunity,
            note=note,
        )
    except IntegrityError:
        messages.warning(request, "Вы уже отправляли эту рекомендацию работодателю.")
        return redirect(request.META.get("HTTP_REFERER", "/"))

    ref_name = referred.full_name or referred.username
    body = (
        f"Студент {request.user.username} рекомендует кандидата {ref_name} "
        f"на вакансию «{opportunity.title}»."
    )
    if note:
        body += f" Комментарий: {note}"

    Notification.objects.create(
        user=employer,
        message=body,
        notification_type="student_referral",
        opportunity_title=opportunity.title,
        opportunity_id=opportunity.id,
        company_name=opportunity.company.name,
    )

    from messaging.services import get_or_create_employer_thread, send_message

    thread, _ = get_or_create_employer_thread(
        student=request.user,
        employer=employer,
        opportunity=opportunity,
        referral=ref,
    )
    
    # Создаем HTML-сообщение со ссылками
    profile_url = f'/users/profile/{referred.id}/'
    opp_url = f'/opportunities/{opportunity.id}/'
    chat_body = (
        f'Рекомендую кандидата <a href="{profile_url}" style="color: #60A2E2; text-decoration: none;">{ref_name}</a> '
        f'на «<a href="{opp_url}" style="color: #60A2E2; text-decoration: none;">{opportunity.title}</a>».'
    )
    if note:
        chat_body += f" ({note})"
    
    send_message(thread, request.user, chat_body, is_html=True)

    messages.success(request, "Работодатель получил рекомендацию и сообщение в чате.")
    return redirect(request.META.get("HTTP_REFERER", "/"))
