
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.db.models import Q

from teams.models import TeamMembership

from .models import Evidence, EvidenceReview
from .forms import EvidenceForm, EvidenceReviewForm
from evidence.integration import (
    evidence_submitted,
    evidence_reviewed,
    evidence_resubmitted,
)
from recognition.services import award_points_once


# =====================================================
# PERMISSION HELPERS
# =====================================================

def is_platform_admin(user):
    return (
        user.is_authenticated
        and (
            user.is_staff
            or user.is_superuser
            or getattr(user, "role", None) == "admin"
        )
    )


def has_evidence_team_access(user, evidence):
    """Check whether the user can access the evidence's team."""

    if is_platform_admin(user):
        return True

    return TeamMembership.objects.filter(
        team=evidence.project.team,
        user=user,
        status="active"
    ).exists()


def can_review_evidence(user, evidence):
    """
    Allow authorised project and team managers,
    facilitators, mentors and administrators to review.
    """

    if is_platform_admin(user):
        return True

    membership = TeamMembership.objects.filter(
        team=evidence.project.team,
        user=user,
        status="active"
    ).first()

    if not membership:
        return False

    is_team_leader = membership.role == "leader"

    is_project_manager = (
        evidence.project.project_manager_id == user.pk
    )

    is_facilitator_or_mentor = getattr(
        user, "role", None
    ) in ["facilitator", "mentor"]

    return (
        is_team_leader
        or is_project_manager
        or is_facilitator_or_mentor
    )


def get_accessible_evidence(request, evidence_id):
    evidence = get_object_or_404(
        Evidence.objects.select_related(
            "project",
            "project__team",
            "submitted_by",
            "milestone",
            "task"
        ),
        pk=evidence_id
    )

    if not has_evidence_team_access(request.user, evidence):
        raise PermissionDenied(
            "You do not have permission to access this evidence."
        )

    return evidence


# =====================================================
# EVIDENCE LIST
# =====================================================

@login_required
def evidence_list(request):

    if is_platform_admin(request.user):
        evidence_items = Evidence.objects.all()
    else:
        evidence_items = Evidence.objects.filter(
            project__team__memberships__user=request.user,
            project__team__memberships__status="active"
        ).distinct()

    evidence_items = evidence_items.select_related(
        "project",
        "submitted_by"
    )

    context = {
        "evidence_items": evidence_items,
    }

    return render(
        request,
        "evidence/evidence_list.html",
        context
    )


# =====================================================
# MY EVIDENCE
# =====================================================

@login_required
def my_evidence(request):

    evidence_items = Evidence.objects.filter(
        submitted_by=request.user
    ).select_related(
        "project",
        "milestone",
        "task"
    )

    return render(
        request,
        "evidence/my_evidence.html",
        {
            "evidence_items": evidence_items,
        }
    )


# =====================================================
# SUBMIT EVIDENCE
# =====================================================

@login_required
def evidence_create(request):

    if request.method == "POST":
        form = EvidenceForm(
            request.POST,
            request.FILES,
            user=request.user
        )

        if form.is_valid():
            evidence = form.save(commit=False)

            evidence.submitted_by = request.user
            evidence.status = "pending"

            # Validate model-level project relationships.
            evidence.full_clean(
                exclude=["file"]
            )

            with transaction.atomic():
                evidence.save()
                evidence_submitted(
                    request=request,
                    evidence=evidence,
                )

            messages.success(
                request,
                "Your evidence has been submitted successfully."
            )

            return redirect(
                "evidence:evidence_detail",
                evidence_id=evidence.pk
            )

    else:
        form = EvidenceForm(user=request.user)

    return render(
        request,
        "evidence/evidence_form.html",
        {
            "form": form,
            "page_title": "Submit Evidence",
            "button_text": "Submit Evidence",
        }
    )


# =====================================================
# EVIDENCE DETAILS
# =====================================================

@login_required
def evidence_detail(request, evidence_id):

    evidence = get_accessible_evidence(
        request,
        evidence_id
    )

    reviews = evidence.reviews.select_related(
        "reviewer"
    ).all()

    context = {
        "evidence": evidence,
        "reviews": reviews,
        "can_review": can_review_evidence(
            request.user,
            evidence
        ),
        "is_owner": (
            evidence.submitted_by_id == request.user.pk
        ),
    }

    return render(
        request,
        "evidence/evidence_detail.html",
        context
    )


# =====================================================
# REVIEW EVIDENCE
# =====================================================

@login_required
def evidence_review(request, evidence_id):

    evidence = get_accessible_evidence(
        request,
        evidence_id
    )

    if not can_review_evidence(request.user, evidence):
        raise PermissionDenied(
            "You are not authorised to review this evidence."
        )

    if evidence.submitted_by_id == request.user.pk:
        raise PermissionDenied(
            "You cannot review your own evidence."
        )

    if evidence.status in ["approved", "rejected"]:
        messages.error(
            request,
            "This evidence has already received a final decision."
        )

        return redirect(
            "evidence:evidence_detail",
            evidence_id=evidence.pk
        )

    if request.method == "POST":

        form = EvidenceReviewForm(request.POST)

        if form.is_valid():

            with transaction.atomic():

                evidence = Evidence.objects.select_for_update().get(
                    pk=evidence.pk
                )

                # Recheck status after acquiring the database lock.
                if evidence.status in ["approved", "rejected"]:
                    messages.error(
                        request,
                        "This evidence has already received a final decision."
                    )

                    return redirect(
                        "evidence:evidence_detail",
                        evidence_id=evidence.pk
                    )

                decision = form.cleaned_data["decision"]

                review = EvidenceReview.objects.create(
                    evidence=evidence,
                    reviewer=request.user,
                    decision=decision,
                    comments=form.cleaned_data["comments"]
                )

                evidence.status = decision
                evidence.save(update_fields=["status", "updated_at"])

                evidence_reviewed(
                    request=request,
                    evidence=evidence,
                    review=review,
                )

                # Award the submitter once when evidence is approved.
                if decision == "approved":
                    award_points_once(
                        user=evidence.submitted_by,
                        points=20,
                        reason=f"Evidence approved: {evidence.title}",
                        awarded_by=request.user,
                        reference=f"evidence-approved:{evidence.pk}",
                    )

            messages.success(
                request,
                "Evidence review submitted successfully."
            )

            return redirect(
                "evidence:evidence_detail",
                evidence_id=evidence.pk
            )

    else:
        form = EvidenceReviewForm()

    return render(
        request,
        "evidence/evidence_review.html",
        {
            "form": form,
            "evidence": evidence,
        }
    )


# =====================================================
# SECURE EVIDENCE DOWNLOAD
# =====================================================

@login_required
def evidence_download(request, evidence_id):

    evidence = get_accessible_evidence(
        request,
        evidence_id
    )

    if not evidence.file:
        raise Http404("Evidence file not found.")

    try:
        file_handle = evidence.file.open("rb")
    except (FileNotFoundError, OSError):
        raise Http404("Evidence file is unavailable.")

    filename = evidence.file.name.split("/")[-1]

    from audit.services import log_action
    log_action(
        request=request,
        actor=request.user,
        action="evidence.downloaded",
        object_type="Evidence",
        object_id=evidence.pk,
        description=f"Downloaded evidence '{evidence.title}'.",
        metadata={"project_id": str(evidence.project_id)},
    )

    # Always serve as an attachment, not an executable preview.
    response = FileResponse(
        file_handle,
        as_attachment=True,
        filename=filename
    )

    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"

    return response

# =====================================================
# PARTICIPANT EVIDENCE RESUBMISSION
# =====================================================

@login_required
def evidence_resubmit(request, evidence_id):

    evidence = get_object_or_404(
        Evidence,
        pk=evidence_id,
        submitted_by=request.user
    )

    if evidence.status != "changes_requested":
        messages.error(
            request,
            "This evidence is not eligible for resubmission."
        )
        return redirect(
            "evidence:evidence_detail",
            evidence_id=evidence.pk
        )

    if request.method == "POST":
        form = EvidenceForm(
            request.POST,
            request.FILES,
            instance=evidence,
            user=request.user
        )
        # A resubmission must remain attached to its original project.
        if "project" in form.fields:
            form.fields["project"].queryset = form.fields["project"].queryset.filter(
                pk=evidence.project_id
            )
            form.fields["project"].disabled = True

        if form.is_valid():
            revised_evidence = form.save(commit=False)

            # Preserve ownership and original project.
            revised_evidence.submitted_by = request.user
            revised_evidence.project = evidence.project

            # Reset status for a new review.
            revised_evidence.status = "pending"

            revised_evidence.full_clean(exclude=["file"])
            with transaction.atomic():
                revised_evidence.save()
                evidence_resubmitted(
                    request=request,
                    evidence=revised_evidence,
                )

            messages.success(
                request,
                "Your revised evidence has been submitted for review."
            )

            return redirect(
                "evidence:evidence_detail",
                evidence_id=evidence.pk
            )

    else:
        form = EvidenceForm(
            instance=evidence,
            user=request.user
        )
        if "project" in form.fields:
            form.fields["project"].queryset = form.fields["project"].queryset.filter(
                pk=evidence.project_id
            )
            form.fields["project"].disabled = True

    return render(
        request,
        "evidence/evidence_form.html",
        {
            "form": form,
            "page_title": "Resubmit Evidence",
            "button_text": "Submit Revised Evidence",
            "evidence": evidence,
        }
    )


# =====================================================
# REVIEW QUEUE
# =====================================================

@login_required
def evidence_review_queue(request):

    if is_platform_admin(request.user):
        evidence_items = Evidence.objects.all()

    else:
        memberships = TeamMembership.objects.filter(
            user=request.user,
            status="active"
        )

        if getattr(request.user, "role", None) in [
            "facilitator", "mentor"
        ]:
            # This currently uses active team membership.
            # Explicit facilitator/mentor assignments can be
            # incorporated when those relationships are defined.
            pass

        if not memberships.exists():
            raise PermissionDenied(
                "You are not authorised to access the review queue."
            )

        evidence_items = Evidence.objects.filter(
            project__team__memberships__in=memberships
        ).exclude(
            submitted_by=request.user
        ).filter(
            status__in=[
                "pending",
                "under_review",
                "changes_requested",
            ]
        ).distinct()

        # Restrict the queue to evidence the user can review.
        if getattr(request.user, "role", None) not in [
            "facilitator", "mentor"
        ]:
            leader_teams = memberships.filter(
                role="leader"
            ).values_list("team_id", flat=True)

            managed_projects = request.user.managed_projects.values_list(
                "pk", flat=True
            )

            evidence_items = evidence_items.filter(
                Q(project__team_id__in=leader_teams)
                | Q(project_id__in=managed_projects)
            )

    evidence_items = evidence_items.select_related(
        "project",
        "submitted_by"
    ).order_by("-submission_date")

    return render(
        request,
        "evidence/evidence_review_queue.html",
        {
            "evidence_items": evidence_items,
        }
    )


