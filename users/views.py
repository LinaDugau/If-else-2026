from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, render, redirect
from django.db import models

from .forms import RegisterForm
from .models import User


def register(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Specify the backend when logging in after registration
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            return redirect("home")
    else:
        form = RegisterForm()

    return render(request, "users/register.html", {"form": form})


@login_required
def profile(request, user_id: int):
    profile_user = get_object_or_404(User, id=user_id)

    is_owner = request.user.id == profile_user.id
    is_contact = False
    profile_hidden = False
    
    if not is_owner and request.user.role == "student" and profile_user.role == "student":
        from networking.models import Contact

        is_contact = Contact.objects.filter(
            models.Q(user1=request.user, user2=profile_user)
            | models.Q(user1=profile_user, user2=request.user)
        ).exists()

    # Проверяем доступ к профилю
    if not is_owner:
        # Работодатель может видеть профили студентов
        if request.user.role == "employer" and profile_user.role == "student":
            pass
        # Студент может видеть профили работодателей
        elif request.user.role == "student" and profile_user.role == "employer":
            pass
        # Куратор может видеть все профили
        elif request.user.role == "curator":
            pass
        # Студент может видеть профили других студентов только если они публичные или они контакты
        elif request.user.role == "student" and profile_user.role == "student":
            if not profile_user.profile_public and not is_contact:
                profile_hidden = True
        # Для остальных случаев проверяем публичность
        elif not profile_user.profile_public:
            profile_hidden = True

    company = None
    if profile_user.role == "employer":
        from companies.models import Company

        company = Company.objects.filter(owner=profile_user).first()

    applications = None
    can_view_applications = is_owner or profile_user.applications_public
    if can_view_applications and not profile_hidden:
        from applications.models import Application

        applications = (
            Application.objects.filter(user=profile_user)
            .select_related("opportunity", "opportunity__company")
            .order_by("-created_at")[:100]
        )

    return render(
        request,
        "users/profile.html",
        {
            "profile_user": profile_user,
            "is_owner": is_owner,
            "is_contact": is_contact,
            "profile_hidden": profile_hidden,
            "can_view_applications": can_view_applications,
            "applications": applications,
            "company": company,
        },
    )


import logging
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.contrib.auth.forms import SetPasswordForm
from django.contrib import messages as django_messages

logger = logging.getLogger(__name__)


def password_reset_request(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        user = User.objects.filter(username=username).first()
        if user:
            token = default_token_generator.make_token(user)
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            reset_url = request.build_absolute_uri(f"/users/password_reset/{uid}/{token}/")
            logger.warning(
                "PASSWORD RESET LINK for user '%s': %s", user.username, reset_url
            )
            return render(request, "users/password_reset_link.html", {"reset_url": reset_url})
        else:
            django_messages.error(request, "Пользователь с таким логином не найден.")
    return render(request, "users/password_reset.html")


def password_reset_confirm(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    validlink = user is not None and default_token_generator.check_token(user, token)

    if request.method == "POST" and validlink:
        form = SetPasswordForm(user, request.POST)
        if form.is_valid():
            form.save()
            logger.warning("PASSWORD RESET COMPLETE for user '%s'", user.username)
            return redirect("password_reset_complete")
    else:
        form = SetPasswordForm(user) if validlink else None

    return render(request, "users/password_reset_confirm.html", {
        "form": form,
        "validlink": validlink,
    })


def password_reset_complete(request):
    return render(request, "users/password_reset_complete.html")
