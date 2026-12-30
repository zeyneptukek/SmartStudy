from .models import Notification


def unread(request):
    """Unread notification count for the sidebar badge (live.js keeps it fresh)."""
    if request.user.is_authenticated:
        return {'unread_count': Notification.objects.filter(user=request.user, read=False).count()}
    return {}
