
import uuid
import os

from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError

from projects.models import Project, ProjectMilestone, ProjectTask


def evidence_upload_path(instance, filename):
    extension = os.path.splitext(filename)[1].lower()

    return (
        f"evidence/{instance.project_id}/"
        f"{instance.submitted_by_id}/"
        f"{uuid.uuid4()}{extension}"
    )


class Evidence(models.Model):

    TYPE_CHOICES = [
        ("document", "Document"),
        ("image", "Image"),
        ("video", "Video"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("pending", "Pending Review"),
        ("under_review", "Under Review"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("changes_requested", "Changes Requested"),
    ]

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="evidence"
    )

    milestone = models.ForeignKey(
        ProjectMilestone,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="evidence"
    )

    task = models.ForeignKey(
        ProjectTask,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="evidence"
    )

    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="submitted_evidence"
    )

    title = models.CharField(max_length=200)

    description = models.TextField()

    evidence_type = models.CharField(
        max_length=20,
        choices=TYPE_CHOICES,
        default="document"
    )

    file = models.FileField(
        upload_to=evidence_upload_path
    )

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="pending"
    )

    submission_date = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["-submission_date"]
        indexes = [
            models.Index(
                fields=["status", "submission_date"]
            ),
            models.Index(
                fields=["project", "submitted_by"]
            ),
        ]

    def clean(self):
        super().clean()

        if self.milestone and self.project_id:
            if self.milestone.project_id != self.project_id:
                raise ValidationError({
                    "milestone":
                    "The milestone must belong to the selected project."
                })

        if self.task and self.project_id:
            if self.task.project_id != self.project_id:
                raise ValidationError({
                    "task":
                    "The task must belong to the selected project."
                })

        if self.task and self.milestone:
            if self.task.milestone_id != self.milestone_id:
                raise ValidationError({
                    "task":
                    "The selected task must belong to the selected milestone."
                })

    def __str__(self):
        return f"{self.title} - {self.submitted_by}"


class EvidenceReview(models.Model):

    DECISION_CHOICES = [
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("changes_requested", "Changes Requested"),
    ]

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    evidence = models.ForeignKey(
        Evidence,
        on_delete=models.CASCADE,
        related_name="reviews"
    )

    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="evidence_reviews"
    )

    decision = models.CharField(
        max_length=30,
        choices=DECISION_CHOICES
    )

    comments = models.TextField()

    reviewed_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["-reviewed_at"]

    def __str__(self):
        return (
            f"{self.evidence.title} - "
            f"{self.get_decision_display()}"
        )
