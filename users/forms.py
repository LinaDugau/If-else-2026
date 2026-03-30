from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model

from .models import User


class LoginForm(AuthenticationForm):
    """При верном пароле, но is_active=False — явное сообщение о блокировке, без маскировки под «неверный пароль»."""

    def clean(self):
        username = self.cleaned_data.get("username")
        password = self.cleaned_data.get("password")
        if username and password:
            u = get_user_model().objects.filter(username=username).first()
            if u is not None and u.check_password(password) and not u.is_active:
                raise ValidationError(
                    "Аккаунт заблокирован модератором. Вход в систему недоступен.",
                    code="inactive",
                )
        return super().clean()


class RegisterForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput)
    password_confirm = forms.CharField(widget=forms.PasswordInput, label="Confirm password")

    class Meta:
        model = User
        fields = ["username", "email", "role", "full_name", "university", "graduation_year"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Скрываем роль куратора из публичной регистрации
        self.fields['role'].choices = [
            ("student", "Студент"),
            ("employer", "Работодатель"),
        ]

    def clean_password_confirm(self):
        cd = self.cleaned_data
        if cd["password"] != cd["password_confirm"]:
            raise forms.ValidationError("Пароли не совпадают")
        return cd["password_confirm"]

    def clean_role(self):
        role = self.cleaned_data.get("role")
        if role not in ("student", "employer"):
            raise ValidationError("Недопустимая роль.")
        return role
    
    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user


class StudentProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = [
            "full_name",
            "university",
            "graduation_year",
            "bio",
            "skills",
            "github_url",
            "portfolio_url",
            "linkedin_url",
            "city",
            "phone",
            "avatar",
            "profile_public",
            "applications_public",
        ]
        widgets = {
            "bio": forms.Textarea(attrs={"rows": 4, "class": "form-control"}),
            "skills": forms.Textarea(attrs={"rows": 2, "placeholder": "Python, Django, JavaScript, ...", "class": "form-control"}),
            "full_name": forms.TextInput(attrs={"class": "form-control"}),
            "university": forms.TextInput(attrs={"class": "form-control"}),
            "graduation_year": forms.NumberInput(attrs={"class": "form-control"}),
            "github_url": forms.URLInput(attrs={"class": "form-control"}),
            "portfolio_url": forms.URLInput(attrs={"class": "form-control"}),
            "linkedin_url": forms.URLInput(attrs={"class": "form-control"}),
            "city": forms.TextInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "avatar": forms.FileInput(attrs={"class": "form-control"}),
        }
