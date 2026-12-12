from django.utils import timezone
from .models import Notification


def create_notification(*, recipient, title, message, category="general",
                        link_url="", actor=None):
    """Create one persistent in-app notification."""
    return Notification.objects.create(
        recipient=recipient,
        actor=actor,
        category=category,
        title=title,
        message=message,
        link_url=link_url or "",
    )


def mark_notification_read(notification, user):
    """Mark a notification read only when it belongs to the requesting user."""
    if notification.recipient_id != user.pk:
        return False
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=["is_read", "read_at"])
    return True
