from django.conf import settings
from django.db import models
import uuid


class Notification(models.Model):
    """A persistent in-app notification delivered to one user."""

    class Category(models.TextChoices):
        EVIDENCE_SUBMITTED = "evidence_submitted", "Evidence submitted"
        EVIDENCE_REVIEWED = "evidence_reviewed", "Evidence reviewed"
        EVIDENCE_RESUBMITTED = "evidence_resubmitted", "Evidence resubmitted"
        GENERAL = "general", "General"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications_sent",
    )
    category = models.CharField(
        max_length=40,
        choices=Category.choices,
        default=Category.GENERAL,
    )
    title = models.CharField(max_length=180)
    message = models.TextField()
    link_url = models.CharField(max_length=500, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "is_read", "created_at"]),
        ]

    def __str__(self):
        return f"{self.title} — {self.recipient}"
