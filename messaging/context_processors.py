from .services import unread_count_for


def messages_unread(request):
    if not request.user.is_authenticated:
        return {"messages_unread_count": 0}
    if getattr(request.user, "role", None) not in ("student", "employer"):
        return {"messages_unread_count": 0}
    return {"messages_unread_count": unread_count_for(request.user)}
