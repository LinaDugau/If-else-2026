from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class EmailOrUsernameBackend(ModelBackend):
    """Вход по логину или по email (в т.ч. для кураторов по ТЗ)."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None or password is None:
            return None
        User = get_user_model()
        key = username.strip()
        user = User.objects.filter(username__iexact=key).first()
        if user is None and "@" in key:
            user = User.objects.filter(email__iexact=key).first()
        if user is None:
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
