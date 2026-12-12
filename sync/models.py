import uuid
from django.conf import settings
from django.db import models

class SyncOperation(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"), ("processing", "Processing"),
        ("synced", "Synced"), ("conflict", "Conflict"), ("failed", "Failed"),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="sync_operations")
    operation_id = models.UUIDField()
    operation_type = models.CharField(max_length=100)
    payload = models.JSONField(default=dict)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["user", "operation_id"],
                                                 name="unique_user_sync_operation")]
        indexes = [models.Index(fields=["user", "status"]),
                   models.Index(fields=["created_at"])]

    def __str__(self):
        return f"{self.user} - {self.operation_type} - {self.status}"
