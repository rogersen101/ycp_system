from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import TeamForm, TeamInvitationForm
from .models import Team, TeamMembership, TeamInvitation

User = get_user_model()


def can_create_team(user):
    """Return whether this user may create a team."""
    return user.is_authenticated and (
        user.is_staff
        or user.is_superuser
        or user.role in ["participant", "facilitator", "admin"]
    )


def can_manage_team(user, team):
    """Team leaders manage their own team; platform managers oversee teams."""
    if not user.is_authenticated:
        return False

    if user.is_staff or user.is_superuser or user.role in ["admin", "facilitator"]:
        return True

    return TeamMembership.objects.filter(
        team=team,
        user=user,
        role="leader",
        status="active",
    ).exists()


@login_required
def team_list(request):
    """Show teams available to the current user."""
    if request.user.is_staff or request.user.is_superuser or request.user.role in [
        "admin", "facilitator"
    ]:
        teams = Team.objects.filter(status="active")
    else:
        teams = Team.objects.filter(
            memberships__user=request.user,
            memberships__status="active",
            status="active",
        ).distinct()

    return render(request, "teams/team_list.html", {"teams": teams})


@login_required
def create_team(request):
    """Create a team and make its creator the first Team Leader."""
    if not can_create_team(request.user):
        raise PermissionDenied("You do not have permission to create a team.")

    if request.method == "POST":
        form = TeamForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                team = form.save(commit=False)
                team.created_by = request.user
                team.save()
                TeamMembership.objects.create(
                    team=team,
                    user=request.user,
                    role="leader",
                    status="active",
                )

            messages.success(
                request,
                "Your team has been created successfully. You are now its Team Leader.",
            )
            return redirect("teams:team_detail", pk=team.pk)
    else:
        form = TeamForm()

    return render(request, "teams/create_team.html", {"form": form})


@login_required
def team_detail(request, pk):
    """Display a team only to its active members and authorised managers."""
    team = get_object_or_404(
        Team.objects.prefetch_related("memberships__user"),
        pk=pk,
        status="active",
    )

    is_member = TeamMembership.objects.filter(
        team=team, user=request.user, status="active"
    ).exists()
    is_manager = can_manage_team(request.user, team)

    if not (is_member or is_manager):
        raise PermissionDenied("You are not authorised to view this team.")

    memberships = team.memberships.filter(
        status="active"
    ).select_related("user").order_by("role", "joined_at")

    current_membership = memberships.filter(user=request.user).first()

    return render(request, "teams/team_detail.html", {
        "team": team,
        "memberships": memberships,
        "is_member": is_member,
        "is_manager": is_manager,
        "current_membership": current_membership,
    })


@login_required
def invite_member(request, pk):
    """Allow a team leader or platform manager to invite a registered user."""
    team = get_object_or_404(Team, pk=pk)

    if not can_manage_team(request.user, team):
        raise PermissionDenied("You are not authorised to invite members.")

    if request.method == "POST":
        form = TeamInvitationForm(request.POST)
        if form.is_valid():
            invitee = form.cleaned_data["invitee"]
            message = form.cleaned_data.get("message", "")

            if invitee.pk == request.user.pk:
                form.add_error("email", "You cannot invite yourself.")
            elif TeamMembership.objects.filter(
                team=team, user=invitee, status="active"
            ).exists():
                form.add_error("email", "This user is already an active team member.")
            elif team.is_full:
                form.add_error(None, "This team has reached its membership capacity.")
            elif TeamInvitation.objects.filter(
                team=team, invitee=invitee, status="pending"
            ).exists():
                form.add_error("email", "A pending invitation already exists for this user.")
            else:
                TeamInvitation.objects.create(
                    team=team,
                    invitee=invitee,
                    invited_by=request.user,
                    message=message,
                )
                messages.success(request, f"Invitation sent to {invitee.email}.")
                return redirect("teams:team_detail", pk=team.pk)
    else:
        form = TeamInvitationForm()

    return render(request, "teams/invite_member.html", {
        "team": team,
        "form": form,
    })


@login_required
def my_invitations(request):
    """Show pending invitations addressed to the logged-in user."""
    invitations = TeamInvitation.objects.filter(
        invitee=request.user,
        status="pending",
    ).select_related("team", "invited_by").order_by("-created_at")

    expired_ids = [
        invitation.pk for invitation in invitations if invitation.is_expired
    ]
    if expired_ids:
        TeamInvitation.objects.filter(
            pk__in=expired_ids, status="pending"
        ).update(status="expired")
        invitations = invitations.exclude(pk__in=expired_ids)

    return render(request, "teams/my_invitations.html", {
        "invitations": invitations,
    })


@login_required
@require_POST
def accept_invitation(request, invitation_id):
    """Accept only the current user's pending, unexpired invitation."""
    with transaction.atomic():
        invitation = get_object_or_404(
            TeamInvitation.objects.select_for_update(),
            pk=invitation_id,
            invitee=request.user,
        )

        if invitation.status != "pending":
            messages.error(request, "This invitation is no longer pending.")
            return redirect("teams:my_invitations")

        if invitation.is_expired:
            invitation.status = "expired"
            invitation.save(update_fields=["status"])
            messages.error(request, "This invitation has expired.")
            return redirect("teams:my_invitations")

        # Lock the team row before checking capacity to reduce concurrent overbooking.
        team = get_object_or_404(
            Team.objects.select_for_update(),
            pk=invitation.team_id,
        )

        membership = TeamMembership.objects.filter(
            team=team, user=request.user
        ).first()

        if membership and membership.status == "active":
            messages.warning(request, "You are already an active member of this team.")
            return redirect("teams:my_invitations")

        if team.is_full:
            messages.error(
                request,
                "This team is now full. You cannot accept the invitation.",
            )
            return redirect("teams:my_invitations")

        if membership:
            membership.status = "active"
            membership.role = "member"
            membership.joined_at = timezone.now()
            membership.save(update_fields=["status", "role", "joined_at", "updated_at"])
        else:
            TeamMembership.objects.create(
                team=team,
                user=request.user,
                role="member",
                status="active",
            )

        invitation.status = "accepted"
        invitation.responded_at = timezone.now()
        invitation.save(update_fields=["status", "responded_at"])

    messages.success(request, f"You have successfully joined {team.name}.")
    return redirect("teams:team_detail", pk=team.pk)


@login_required
@require_POST
def reject_invitation(request, invitation_id):
    """Reject only the current user's pending invitation."""
    invitation = get_object_or_404(
        TeamInvitation,
        pk=invitation_id,
        invitee=request.user,
        status="pending",
    )

    if invitation.is_expired:
        invitation.status = "expired"
        invitation.save(update_fields=["status"])
        messages.error(request, "This invitation has expired.")
        return redirect("teams:my_invitations")

    invitation.status = "rejected"
    invitation.responded_at = timezone.now()
    invitation.save(update_fields=["status", "responded_at"])
    messages.success(request, "You have rejected the team invitation.")
    return redirect("teams:my_invitations")


@login_required
@require_POST
def remove_member(request, pk, user_id):
    """Allow team managers to deactivate a non-leader membership."""
    team = get_object_or_404(Team, pk=pk)

    if not can_manage_team(request.user, team):
        raise PermissionDenied("You are not authorised to manage this team.")

    membership = get_object_or_404(
        TeamMembership,
        team=team,
        user_id=user_id,
        status="active",
    )

    if membership.role == "leader":
        messages.error(
            request,
            "The Team Leader cannot be removed. Transfer leadership first.",
        )
    elif membership.user_id == request.user.pk and not (
        request.user.is_staff or request.user.is_superuser
        or request.user.role in ["admin", "facilitator"]
    ):
        messages.error(request, "Use the Leave Team action to leave your team.")
    else:
        membership.status = "inactive"
        membership.save(update_fields=["status", "updated_at"])
        messages.success(request, "The member has been removed from the team.")

    return redirect("teams:team_detail", pk=team.pk)


@login_required
@require_POST
def leave_team(request, pk):
    """Allow ordinary members to leave; leaders must transfer leadership first."""
    team = get_object_or_404(Team, pk=pk)

    membership = get_object_or_404(
        TeamMembership,
        team=team,
        user=request.user,
        status="active",
    )

    if membership.role == "leader":
        messages.error(
            request,
            "You cannot leave while you are the Team Leader. "
            "Transfer leadership to another member first.",
        )
        return redirect("teams:team_detail", pk=team.pk)

    membership.status = "inactive"
    membership.save(update_fields=["status", "updated_at"])
    messages.success(request, f"You have left {team.name}.")
    return redirect("teams:team_list")
