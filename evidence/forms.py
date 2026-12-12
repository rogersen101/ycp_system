
import os

from django import forms
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model

from projects.models import Project, ProjectMilestone, ProjectTask
from teams.models import TeamMembership

from .models import Evidence

User = get_user_model()


# =====================================================
# EVIDENCE SUBMISSION FORM
# =====================================================

class EvidenceForm(forms.ModelForm):

    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

    ALLOWED_EXTENSIONS = {
        "document": [
            ".pdf", ".doc", ".docx",
            ".xls", ".xlsx", ".ppt", ".pptx"
        ],
        "image": [
            ".jpg", ".jpeg", ".png", ".webp"
        ],
        "video": [
            ".mp4"
        ],
        "other": [
            ".txt", ".csv"
        ],
    }

    class Meta:
        model = Evidence

        fields = [
            "project",
            "milestone",
            "task",
            "title",
            "description",
            "evidence_type",
            "file",
        ]

        widgets = {
            "project": forms.Select(attrs={
                "class": "form-select"
            }),

            "milestone": forms.Select(attrs={
                "class": "form-select"
            }),

            "task": forms.Select(attrs={
                "class": "form-select"
            }),

            "title": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter evidence title"
            }),

            "description": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": "Describe the evidence submitted"
            }),

            "evidence_type": forms.Select(attrs={
                "class": "form-select"
            }),

            "file": forms.ClearableFileInput(attrs={
                "class": "form-control",
                "accept": ".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.jpg,.jpeg,.png,.webp,.mp4,.txt,.csv"
            }),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.user = user

        # Initially restrict project choices.
        self.fields["project"].queryset = Project.objects.none()

        # Initially restrict milestone and task choices.
        self.fields["milestone"].queryset = (
            ProjectMilestone.objects.none()
        )

        self.fields["task"].queryset = ProjectTask.objects.none()

        if user and user.is_authenticated:

            # Users can submit evidence only for projects
            # belonging to teams where they are active members.
            self.fields["project"].queryset = Project.objects.filter(
                team__memberships__user=user,
                team__memberships__status="active"
            ).distinct()

        # Identify the selected project.
        if self.is_bound:
            project_id = self.data.get(
                self.add_prefix("project")
            )
        elif self.instance.pk:
            project_id = self.instance.project_id
        else:
            project_id = None

        if project_id:
            selected_project = Project.objects.filter(
                pk=project_id
            ).first()

            if selected_project and user:
                if TeamMembership.objects.filter(
                    team=selected_project.team,
                    user=user,
                    status="active"
                ).exists():

                    self.fields["milestone"].queryset = (
                        ProjectMilestone.objects.filter(
                            project=selected_project
                        )
                    )

                    self.fields["task"].queryset = (
                        ProjectTask.objects.filter(
                            project=selected_project
                        )
                    )

    def clean_file(self):

        uploaded_file = self.cleaned_data.get("file")

        if not uploaded_file:
            # Existing evidence may retain its file during editing.
            if self.instance and self.instance.pk:
                return self.instance.file

            raise ValidationError(
                "Please select a file to upload."
            )

        # Validate file size.
        if uploaded_file.size > self.MAX_FILE_SIZE:
            raise ValidationError(
                "The maximum permitted file size is 10 MB."
            )

        # Validate file extension.
        extension = os.path.splitext(
            uploaded_file.name
        )[1].lower()

        evidence_type = self.cleaned_data.get("evidence_type")

        allowed = self.ALLOWED_EXTENSIONS.get(
            evidence_type, []
        )

        if extension not in allowed:
            raise ValidationError(
                "This file extension is not permitted for the selected evidence type."
            )

        return uploaded_file

    def clean(self):

        cleaned_data = super().clean()

        project = cleaned_data.get("project")
        milestone = cleaned_data.get("milestone")
        task = cleaned_data.get("task")

        # Ensure the user belongs to the selected project team.
        if project and self.user:

            is_member = TeamMembership.objects.filter(
                team=project.team,
                user=self.user,
                status="active"
            ).exists()

            if not is_member:
                self.add_error(
                    "project",
                    "You must be an active member of this project team."
                )

        # Ensure the milestone belongs to the selected project.
        if project and milestone:
            if milestone.project_id != project.pk:
                self.add_error(
                    "milestone",
                    "The selected milestone does not belong to this project."
                )

        # Ensure the task belongs to the selected project.
        if project and task:
            if task.project_id != project.pk:
                self.add_error(
                    "task",
                    "The selected task does not belong to this project."
                )

        # If both task and milestone are selected,
        # ensure they belong together.
        if task and milestone:
            if task.milestone_id != milestone.pk:
                self.add_error(
                    "task",
                    "The selected task is not associated with this milestone."
                )

        return cleaned_data


# =====================================================
# EVIDENCE REVIEW FORM
# =====================================================

class EvidenceReviewForm(forms.Form):

    decision = forms.ChoiceField(
        choices=[
            ("approved", "Approve"),
            ("rejected", "Reject"),
            ("changes_requested", "Request Changes"),
        ],
        widget=forms.Select(attrs={
            "class": "form-select"
        })
    )

    comments = forms.CharField(
        widget=forms.Textarea(attrs={
            "class": "form-control",
            "rows": 4,
            "placeholder": "Enter review comments and feedback"
        }),
        required=True
    )
