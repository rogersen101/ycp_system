
from django import forms
from django.contrib.auth import get_user_model

from teams.models import Team, TeamMembership
from .models import Project, ProjectMilestone, ProjectTask

User = get_user_model()


# =====================================================
# PROJECT FORM
# =====================================================

class ProjectForm(forms.ModelForm):

    class Meta:
        model = Project

        fields = [
            "team",
            "title",
            "description",
            "objectives",
            "project_manager",
            "start_date",
            "end_date",
            "status",
        ]

        widgets = {
            "team": forms.Select(attrs={
                "class": "form-select"
            }),

            "title": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter project title"
            }),

            "description": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": "Describe the project"
            }),

            "objectives": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Enter project objectives"
            }),

            "project_manager": forms.Select(attrs={
                "class": "form-select"
            }),

            "start_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date"
            }),

            "end_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date"
            }),

            "status": forms.Select(attrs={
                "class": "form-select"
            }),

            "progress": forms.NumberInput(attrs={
                "class": "form-control",
                "min": 0,
                "max": 100
            }),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.user = user

        # Restrict team selection to teams where
        # the current user has active membership.
        if user and not user.is_staff and not user.is_superuser:
            self.fields["team"].queryset = Team.objects.filter(
                memberships__user=user,
                memberships__status="active"
            ).distinct()

        # Initially no project managers are displayed.
        self.fields["project_manager"].queryset = User.objects.none()

        # Identify selected team.
        if self.is_bound:
            team_id = self.data.get(self.add_prefix("team"))
        elif self.instance.pk:
            team_id = self.instance.team_id
        else:
            team_id = None

        # Only active members of the selected team
        # can be selected as project managers.
        if team_id:
            self.fields["project_manager"].queryset = User.objects.filter(
                team_memberships__team_id=team_id,
                team_memberships__status="active"
            ).distinct()

    def clean(self):
        cleaned_data = super().clean()

        team = cleaned_data.get("team")
        manager = cleaned_data.get("project_manager")
        start_date = cleaned_data.get("start_date")
        end_date = cleaned_data.get("end_date")

        # Validate project dates.
        if start_date and end_date and end_date < start_date:
            self.add_error(
                "end_date",
                "Project end date cannot be earlier than start date."
            )

        # Validate project manager membership.
        if team and manager:
            is_member = TeamMembership.objects.filter(
                team=team,
                user=manager,
                status="active"
            ).exists()

            if not is_member:
                self.add_error(
                    "project_manager",
                    "The project manager must be an active member of the selected team."
                )

        return cleaned_data


# =====================================================
# PROJECT MILESTONE FORM
# =====================================================

class ProjectMilestoneForm(forms.ModelForm):

    class Meta:
        model = ProjectMilestone

        fields = [
            "title",
            "description",
            "due_date",
            "status",
        ]

        widgets = {
            "title": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter milestone title"
            }),

            "description": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Describe the milestone"
            }),

            "due_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date"
            }),

            "status": forms.Select(attrs={
                "class": "form-select"
            }),
        }


# =====================================================
# PROJECT TASK FORM
# =====================================================

class ProjectTaskForm(forms.ModelForm):

    class Meta:
        model = ProjectTask

        fields = [
            "milestone",
            "title",
            "description",
            "assigned_to",
            "due_date",
            "status",
            "priority",
        ]

        widgets = {
            "milestone": forms.Select(attrs={
                "class": "form-select"
            }),

            "title": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter task title"
            }),

            "description": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Describe the task"
            }),

            "assigned_to": forms.Select(attrs={
                "class": "form-select"
            }),

            "due_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date"
            }),

            "status": forms.Select(attrs={
                "class": "form-select"
            }),

            "priority": forms.Select(attrs={
                "class": "form-select"
            }),
        }

    def __init__(self, *args, project=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.project = project

        # Initially restrict available choices.
        self.fields["milestone"].queryset = (
            ProjectMilestone.objects.none()
        )

        self.fields["assigned_to"].queryset = User.objects.none()

        if project:

            # Only milestones belonging to this project.
            self.fields["milestone"].queryset = (
                ProjectMilestone.objects.filter(
                    project=project
                )
            )

            # Only active members of the project's team.
            self.fields["assigned_to"].queryset = User.objects.filter(
                team_memberships__team=project.team,
                team_memberships__status="active"
            ).distinct()

    def clean(self):
        cleaned_data = super().clean()

        milestone = cleaned_data.get("milestone")
        assigned_to = cleaned_data.get("assigned_to")

        # Validate milestone ownership.
        if milestone and self.project:
            if milestone.project_id != self.project.pk:
                self.add_error(
                    "milestone",
                    "The selected milestone does not belong to this project."
                )

        # Validate task assignee membership.
        if assigned_to and self.project:
            is_member = TeamMembership.objects.filter(
                team=self.project.team,
                user=assigned_to,
                status="active"
            ).exists()

            if not is_member:
                self.add_error(
                    "assigned_to",
                    "The assigned user must be an active member of this team."
                )

        return cleaned_data
