from django.contrib.auth import views as auth_views
from django.urls import path

from .forms import LoginForm
from .views import profile, register, password_reset_request, password_reset_confirm, password_reset_complete

# Кастомный view для входа с отладкой
from django.contrib.auth import authenticate, login as auth_login
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import json

@csrf_exempt
def debug_login(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        
        from django.contrib.auth import get_user_model

        u = get_user_model().objects.filter(username=username).first()
        if u is not None and u.check_password(password) and not u.is_active:
            return JsonResponse(
                {"success": False, "message": "Аккаунт заблокирован модератором. Вход в систему недоступен."},
                status=403,
            )

        user = authenticate(request, username=username, password=password)

        if user:
            auth_login(request, user)
            return JsonResponse({"success": True, "message": "Вход успешен"})
        else:
            return JsonResponse({"success": False, "message": "Неверные данные"})
    
    return JsonResponse({"success": False, "message": "Только POST запрос"})

urlpatterns = [
    path("register/", register, name="register"),
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="users/login.html",
            authentication_form=LoginForm,
        ),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("profile/<int:user_id>/", profile, name="profile"),
    path("debug-login/", debug_login, name="debug_login"),
    path("password_reset/", password_reset_request, name="password_reset"),
    path("password_reset/<uidb64>/<token>/", password_reset_confirm, name="password_reset_confirm"),
    path("password_reset/complete/", password_reset_complete, name="password_reset_complete"),
]
