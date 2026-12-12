"""
Centralised notification and audit helpers for Evidence events.

Expected existing relationships:
- Evidence.project
- Evidence.project.team
- Evidence.project.project_manager
- Team.memberships with user, role and status fields
- Evidence.submitted_by
"""
from django.urls import reverse

from notifications.models import Notification
from notifications.services import create_notification
from audit.services import log_action


def _evidence_url(evidence):
    return reverse("evidence:evidence_detail", kwargs={"evidence_id": evidence.pk})


def _review_recipients(evidence, exclude_user=None):
    """Active team leaders and the project manager, without duplicate recipients."""
    recipients = {}
    team = evidence.project.team

    for membership in team.memberships.filter(
        role="leader", status="active"
    ).select_related("user"):
        user = membership.user
        if exclude_user is None or user.pk != exclude_user.pk:
            recipients[user.pk] = user

    manager = evidence.project.project_manager
    if manager and (exclude_user is None or manager.pk != exclude_user.pk):
        recipients[manager.pk] = manager

    return list(recipients.values())


def evidence_submitted(*, request, evidence):
    recipients = _review_recipients(evidence, exclude_user=evidence.submitted_by)
    for recipient in recipients:
        create_notification(
            recipient=recipient,
            actor=request.user,
            category=Notification.Category.EVIDENCE_SUBMITTED,
            title="New evidence submitted",
            message=(
                f"{evidence.submitted_by} submitted '{evidence.title}' "
                f"for project '{evidence.project.title}'."
            ),
            link_url=_evidence_url(evidence),
        )

    log_action(
        request=request,
        actor=request.user,
        action="evidence.submitted",
        object_type="Evidence",
        object_id=evidence.pk,
        description=f"Submitted evidence '{evidence.title}'.",
        metadata={
            "project_id": str(evidence.project_id),
            "status": evidence.status,
            "evidence_type": evidence.evidence_type,
        },
    )


def evidence_reviewed(*, request, evidence, review):
    decision_label = review.get_decision_display()
    create_notification(
        recipient=evidence.submitted_by,
        actor=request.user,
        category=Notification.Category.EVIDENCE_REVIEWED,
        title=f"Evidence {decision_label.lower()}",
        message=(
            f"Your evidence '{evidence.title}' was reviewed. "
            f"Decision: {decision_label}."
        ),
        link_url=_evidence_url(evidence),
    )

    log_action(
        request=request,
        actor=request.user,
        action=f"evidence.reviewed.{review.decision}",
        object_type="Evidence",
        object_id=evidence.pk,
        description=f"Reviewed evidence '{evidence.title}': {decision_label}.",
        metadata={
            "review_id": str(review.pk),
            "decision": review.decision,
            "evidence_status": evidence.status,
        },
    )


def evidence_resubmitted(*, request, evidence):
    for recipient in _review_recipients(evidence, exclude_user=evidence.submitted_by):
        create_notification(
            recipient=recipient,
            actor=request.user,
            category=Notification.Category.EVIDENCE_RESUBMITTED,
            title="Evidence resubmitted",
            message=(
                f"{evidence.submitted_by} resubmitted '{evidence.title}' "
                f"for project '{evidence.project.title}'."
            ),
            link_url=_evidence_url(evidence),
        )

    log_action(
        request=request,
        actor=request.user,
        action="evidence.resubmitted",
        object_type="Evidence",
        object_id=evidence.pk,
        description=f"Resubmitted evidence '{evidence.title}'.",
        metadata={
            "project_id": str(evidence.project_id),
            "status": evidence.status,
            "evidence_type": evidence.evidence_type,
        },
    )
