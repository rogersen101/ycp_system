import uuid
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class Achievement(models.Model):
    class Category(models.TextChoices):
        LEARNING = "learning", "Learning"
        TEAMWORK = "teamwork", "Teamwork"
        LEADERSHIP = "leadership", "Leadership"
        PROJECT = "project", "Project delivery"
        INNOVATION = "innovation", "Innovation"
        GENERAL = "general", "General"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField()
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.GENERAL)
    icon = models.CharField(max_length=80, blank=True, help_text="Bootstrap icon class, e.g. bi bi-trophy")
    points = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["category", "name"]

    def __str__(self):
        return self.name


class UserAchievement(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="achievements")
    achievement = models.ForeignKey(Achievement, on_delete=models.PROTECT, related_name="awards")
    awarded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="achievements_awarded")
    reason = models.TextField(blank=True)
    awarded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-awarded_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "achievement"], name="unique_user_achievement")
        ]

    def __str__(self):
        return f"{self.user} — {self.achievement}"


class PointTransaction(models.Model):
    class TransactionType(models.TextChoices):
        EARNED = "earned", "Earned"
        ADJUSTMENT = "adjustment", "Adjustment"
        REDEMPTION = "redemption", "Redemption"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="point_transactions")
    transaction_type = models.CharField(max_length=20, choices=TransactionType.choices, default=TransactionType.EARNED)
    points = models.IntegerField(validators=[MinValueValidator(1)])
    reason = models.CharField(max_length=255)
    reference = models.CharField(max_length=100, blank=True, help_text="Optional reference to an activity, project or event")
    awarded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="points_awarded")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "created_at"])]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "transaction_type", "reference"],
                condition=~Q(reference=""),
                name="unique_user_point_transaction_reference",
            )
        ]

    def __str__(self):
        return f"{self.user}: {self.points} ({self.transaction_type})"


class Certificate(models.Model):
    class Status(models.TextChoices):
        ISSUED = "issued", "Issued"
        REVOKED = "revoked", "Revoked"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    certificate_number = models.CharField(max_length=40, unique=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ycp_certificates")
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    issued_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="certificates_issued")
    issued_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ISSUED)

    class Meta:
        ordering = ["-issued_at"]

    def __str__(self):
        return f"{self.certificate_number} — {self.title}"


class Reward(models.Model):
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    points_required = models.PositiveIntegerField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["points_required", "name"]

    def __str__(self):
        return self.name
