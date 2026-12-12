from .models import AuditLog


def get_request_ip(request):
    """Return the direct client IP. Do not trust forwarded headers by default."""
    if not request:
        return None
    return request.META.get("REMOTE_ADDR")


def log_action(*, request=None, actor=None, action, object_type,
               object_id="", description="", metadata=None):
    """Write an audit event. Avoid passwords, tokens and file contents in metadata."""
    if actor is None and request is not None and getattr(request, "user", None):
        if request.user.is_authenticated:
            actor = request.user

    user_agent = ""
    if request is not None:
        user_agent = request.META.get("HTTP_USER_AGENT", "")[:500]

    return AuditLog.objects.create(
        actor=actor,
        action=action,
        object_type=object_type,
        object_id=str(object_id or ""),
        description=description,
        ip_address=get_request_ip(request),
        user_agent=user_agent,
        metadata=metadata or {},
    )
