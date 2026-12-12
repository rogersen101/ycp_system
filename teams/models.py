
import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.utils import timezone
from datetime import timedelta

def invitation_expiry():
    """
    Set a team invitation to expire seven days
    after it is created.
    """
    return timezone.now() + timedelta(days=7)

class Team(models.Model):

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        ARCHIVED = "archived", "Archived"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    name = models.CharField(
        max_length=150,
    )

    description = models.TextField(
        max_length=2000,
    )

    objectives = models.TextField(
        blank=True,
        max_length=2000,
    )

    country = models.CharField(
        max_length=100,
        blank=True,
    )

    category = models.CharField(
        max_length=100,
        blank=True,
    )

    logo = models.ImageField(
        upload_to="teams/logos/",
        blank=True,
        null=True,
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_teams",
    )

    max_members = models.PositiveIntegerField(
        default=10,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self):
        return self.name

    @property
    def active_member_count(self):
        return self.memberships.filter(
            status=TeamMembership.Status.ACTIVE
        ).count()

    @property
    def available_slots(self):
        return max(
            self.max_members - self.active_member_count,
            0,
        )

    @property
    def is_full(self):
        return self.active_member_count >= self.max_members


class TeamMembership(models.Model):

    class Role(models.TextChoices):
        LEADER = "leader", "Team Leader"
        MEMBER = "member", "Team Member"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    team = models.ForeignKey(
        Team,
        on_delete=models.CASCADE,
        related_name="memberships",
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="team_memberships",
    )

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.MEMBER,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )

    joined_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = ["joined_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["team", "user"],
                name="unique_team_user_membership",
            ),

            models.UniqueConstraint(
                fields=["team"],
                condition=Q(
                    role="leader",
                    status="active",
                ),
                name="one_active_leader_per_team",
            ),
        ]

    def __str__(self):
        return (
            f"{self.user.full_name} - "
            f"{self.team.name} ({self.role})"
        )


class TeamInvitation(models.Model):

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"
        EXPIRED = "expired", "Expired"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    team = models.ForeignKey(
        Team,
        on_delete=models.CASCADE,
        related_name="invitations",
    )

    invitee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="team_invitations",
    )

    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sent_team_invitations",
    )

    message = models.CharField(
        max_length=500,
        blank=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    expires_at = models.DateTimeField(default=invitation_expiry)
    
    
    responded_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["team", "invitee"],
                condition=Q(status="pending"),
                name="unique_pending_team_invitation",
            ),
        ]

    def __str__(self):
        return (
            f"Invitation to {self.invitee.full_name} "
            f"for {self.team.name}"
        )

    @property
    def is_expired(self):
        return (
            self.status == self.Status.PENDING
            and timezone.now() > self.expires_at
        )
