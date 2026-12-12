
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.utils import timezone
from recognition.services import award_points_once
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from teams.models import TeamMembership
from django.db.models import Count, Q
from django.utils import timezone

from .models import Project, ProjectMilestone, ProjectTask
from .forms import (
    ProjectForm,
    ProjectMilestoneForm,
    ProjectTaskForm,
)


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


def has_team_access(user, team):
    """Check whether a user can access a team's projects."""

    if is_platform_admin(user):
        return True

    return TeamMembership.objects.filter(
        team=team,
        user=user,
        status="active"
    ).exists()


def can_manage_project(user, project):
    """Check whether a user can manage a project."""

    if is_platform_admin(user):
        return True

    is_team_leader = TeamMembership.objects.filter(
        team=project.team,
        user=user,
        role="leader",
        status="active"
    ).exists()

    return is_team_leader or project.project_manager_id == user.pk


def get_accessible_project(request, pk):
    """Retrieve a project only if the user can access its team."""

    project = get_object_or_404(
        Project.objects.select_related(
            "team",
            "project_manager",
            "created_by"
        ),
        pk=pk
    )

    if not has_team_access(request.user, project.team):
        messages.error(
            request,
            "You do not have permission to access this project."
        )
        return None

    return project


# =====================================================
# PROJECT LIST
# =====================================================

@login_required
def project_list(request):

    if is_platform_admin(request.user):
        projects = Project.objects.select_related(
            "team",
            "project_manager"
        ).all()
    else:
        projects = Project.objects.filter(
            team__memberships__user=request.user,
            team__memberships__status="active"
        ).select_related(
            "team",
            "project_manager"
        ).distinct()

    context = {
        "projects": projects,
    }

    return render(
        request,
        "projects/project_list.html",
        context
    )


# =====================================================
# CREATE PROJECT
# =====================================================

@login_required
def project_create(request):

    if request.method == "POST":
        form = ProjectForm(
            request.POST,
            user=request.user
        )

        if form.is_valid():

            team = form.cleaned_data["team"]

            if not has_team_access(request.user, team):
                messages.error(
                    request,
                    "You are not a member of the selected team."
                )
                return redirect("projects:project_list")

            is_leader = TeamMembership.objects.filter(
                team=team,
                user=request.user,
                role="leader",
                status="active"
            ).exists()

            if not (is_platform_admin(request.user) or is_leader):
                messages.error(
                    request,
                    "Only a Team Leader or platform administrator "
                    "can create projects for this team."
                )
                return redirect("projects:project_list")

            project = form.save(commit=False)
            project.created_by = request.user
            project.save()

            messages.success(
                request,
                "Project created successfully."
            )

            return redirect(
                "projects:project_detail",
                pk=project.pk
            )

    else:
        form = ProjectForm(user=request.user)

    return render(
        request,
        "projects/project_form.html",
        {
            "form": form,
            "page_title": "Create Project",
            "button_text": "Create Project",
        }
    )


# =====================================================
# PROJECT DETAILS
# =====================================================

@login_required
def project_detail(request, pk):

    project = get_accessible_project(request, pk)

    if project is None:
        return redirect("projects:project_list")

    milestones = project.milestones.all()

    tasks = project.tasks.select_related(
        "assigned_to",
        "milestone"
    ).all()

    context = {
        "project": project,
        "milestones": milestones,
        "tasks": tasks,
        "can_manage": can_manage_project(
            request.user,
            project
        ),
    }

    return render(
        request,
        "projects/project_detail.html",
        context
    )


# =====================================================
# UPDATE PROJECT
# =====================================================

@login_required
def project_update(request, pk):

    project = get_accessible_project(request, pk)

    if project is None:
        return redirect("projects:project_list")

    if not can_manage_project(request.user, project):
        messages.error(
            request,
            "You do not have permission to update this project."
        )
        return redirect(
            "projects:project_detail",
            pk=project.pk
        )

    if request.method == "POST":
        form = ProjectForm(
            request.POST,
            instance=project,
            user=request.user
        )

        if form.is_valid():
            updated_project = form.save(commit=False)

            # Do not allow moving an existing project
            # to another team through this form.
            updated_project.team = project.team
            updated_project.save()

            messages.success(
                request,
                "Project updated successfully."
            )

            return redirect(
                "projects:project_detail",
                pk=project.pk
            )

    else:
        form = ProjectForm(
            instance=project,
            user=request.user
        )

    return render(
        request,
        "projects/project_form.html",
        {
            "form": form,
            "project": project,
            "page_title": "Update Project",
            "button_text": "Save Changes",
        }
    )


# =====================================================
# CREATE PROJECT MILESTONE
# =====================================================

@login_required
def milestone_create(request, pk):

    project = get_accessible_project(request, pk)

    if project is None:
        return redirect("projects:project_list")

    if not can_manage_project(request.user, project):
        messages.error(
            request,
            "You do not have permission to add milestones."
        )
        return redirect(
            "projects:project_detail",
            pk=project.pk
        )

    if request.method == "POST":
        form = ProjectMilestoneForm(request.POST)

        if form.is_valid():
            milestone = form.save(commit=False)
            milestone.project = project
            milestone.save()

            messages.success(
                request,
                "Project milestone created successfully."
            )

            return redirect(
                "projects:project_detail",
                pk=project.pk
            )

    else:
        form = ProjectMilestoneForm()

    return render(
        request,
        "projects/milestone_form.html",
        {
            "form": form,
            "project": project,
            "page_title": "Add Project Milestone",
        }
    )


# =====================================================
# UPDATE PROJECT MILESTONE
# =====================================================

@login_required
def milestone_update(request, pk, milestone_id):

    project = get_accessible_project(request, pk)

    if project is None:
        return redirect("projects:project_list")

    if not can_manage_project(request.user, project):
        messages.error(request, "Permission denied.")
        return redirect(
            "projects:project_detail",
            pk=project.pk
        )

    milestone = get_object_or_404(
        ProjectMilestone,
        pk=milestone_id,
        project=project
    )

    if request.method == "POST":
        form = ProjectMilestoneForm(
            request.POST,
            instance=milestone
        )

        if form.is_valid():
            with transaction.atomic():
                # Lock the milestone and capture its previous state so points
                # are awarded only on the first transition to completed.
                milestone = ProjectMilestone.objects.select_for_update().get(
                    pk=milestone.pk,
                    project=project,
                )
                was_completed = milestone.status == "completed"
                updated_milestone = form.save(commit=False)

                if updated_milestone.status == "completed":
                    if not updated_milestone.completed_at:
                        updated_milestone.completed_at = timezone.now()
                else:
                    updated_milestone.completed_at = None

                updated_milestone.save()

                if not was_completed and updated_milestone.status == "completed":
                    # A milestone has no direct assignee in the supplied model.
                    # Award its 30 points to each distinct participant assigned
                    # to at least one task under that milestone.
                    participant_ids = updated_milestone.tasks.filter(
                        assigned_to__isnull=False
                    ).values_list("assigned_to_id", flat=True).distinct()

                    from django.contrib.auth import get_user_model
                    User = get_user_model()
                    participants = User.objects.filter(pk__in=participant_ids)

                    for participant in participants:
                        award_points_once(
                            user=participant,
                            points=30,
                            reason=f"Project milestone completed: {updated_milestone.title}",
                            awarded_by=request.user,
                            reference=f"project-milestone-completed:{updated_milestone.pk}",
                        )

            messages.success(
                request,
                "Milestone updated successfully."
            )

            return redirect(
                "projects:project_detail",
                pk=project.pk
            )

    else:
        form = ProjectMilestoneForm(instance=milestone)

    return render(
        request,
        "projects/milestone_form.html",
        {
            "form": form,
            "project": project,
            "milestone": milestone,
            "page_title": "Update Project Milestone",
        }
    )


# =====================================================
# CREATE PROJECT TASK
# =====================================================

@login_required
def task_create(request, pk):

    project = get_accessible_project(request, pk)

    if project is None:
        return redirect("projects:project_list")

    if not can_manage_project(request.user, project):
        messages.error(
            request,
            "You do not have permission to assign project tasks."
        )
        return redirect(
            "projects:project_detail",
            pk=project.pk
        )

    if request.method == "POST":
        form = ProjectTaskForm(
            request.POST,
            project=project
        )

        if form.is_valid():
            task = form.save(commit=False)
            task.project = project
            task.created_by = request.user
            task.save()

            messages.success(
                request,
                "Project task created successfully."
            )

            return redirect(
                "projects:project_detail",
                pk=project.pk
            )

    else:
        form = ProjectTaskForm(project=project)

    return render(
        request,
        "projects/task_form.html",
        {
            "form": form,
            "project": project,
            "page_title": "Create Project Task",
        }
    )


# =====================================================
# UPDATE PROJECT TASK
# =====================================================

@login_required
def task_update(request, pk, task_id):

    project = get_accessible_project(request, pk)

    if project is None:
        return redirect("projects:project_list")

    task = get_object_or_404(
        ProjectTask,
        pk=task_id,
        project=project
    )

    # Project managers and team leaders can manage tasks.
    # An assigned member may update their own task status.
    can_update_own_task = (
        task.assigned_to_id == request.user.pk
    )

    if not (
        can_manage_project(request.user, project)
        or can_update_own_task
    ):
        messages.error(
            request,
            "You do not have permission to update this task."
        )
        return redirect(
            "projects:project_detail",
            pk=project.pk
        )

    if request.method == "POST":
        form = ProjectTaskForm(
            request.POST,
            instance=task,
            project=project
        )

        if form.is_valid():
            with transaction.atomic():
                task = ProjectTask.objects.select_for_update().select_related(
                    "assigned_to"
                ).get(pk=task.pk, project=project)
                was_completed = task.status == "completed"

                if can_manage_project(request.user, project):
                    updated_task = form.save(commit=False)
                    updated_task.save()
                else:
                    # Assigned members can only change task status.
                    task.status = form.cleaned_data["status"]
                    task.save(update_fields=["status", "updated_at"])
                    updated_task = task

                if (
                    not was_completed
                    and updated_task.status == "completed"
                    and updated_task.assigned_to_id
                ):
                    award_points_once(
                        user=updated_task.assigned_to,
                        points=10,
                        reason=f"Project task completed: {updated_task.title}",
                        awarded_by=request.user,
                        reference=f"project-task-completed:{updated_task.pk}",
                    )

            messages.success(
                request,
                "Project task updated successfully."
            )

            return redirect(
                "projects:project_detail",
                pk=project.pk
            )

    else:
        form = ProjectTaskForm(
            instance=task,
            project=project
        )

    return render(
        request,
        "projects/task_form.html",
        {
            "form": form,
            "project": project,
            "task": task,
            "page_title": "Update Project Task",
            "can_manage": can_manage_project(
                request.user,
                project
            ),
        }
    )

@login_required
def project_report(request):

    today = timezone.localdate()

    if is_platform_admin(request.user):
        projects = Project.objects.all()
    else:
        projects = Project.objects.filter(
            team__memberships__user=request.user,
            team__memberships__status="active"
        ).distinct()

    projects = projects.annotate(
        total_tasks=Count("tasks", distinct=True),
        completed_tasks=Count(
            "tasks",
            filter=Q(tasks__status="completed"),
            distinct=True
        ),
        overdue_tasks=Count(
            "tasks",
            filter=Q(
                tasks__due_date__lt=today
            ) & ~Q(tasks__status="completed"),
            distinct=True
        )
    ).select_related("team", "project_manager")

    context = {
        "projects": projects,
        "total_projects": projects.count(),
        "active_projects": projects.filter(
            status="active"
        ).count(),
        "completed_projects": projects.filter(
            status="completed"
        ).count(),
        "overdue_tasks": sum(
            project.overdue_tasks for project in projects
        ),
    }

    return render(
        request,
        "projects/project_report.html",
        context
    )

