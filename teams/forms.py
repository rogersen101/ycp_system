
from django import forms
from .models import Team


class TeamForm(forms.ModelForm):
    class Meta:
        model = Team
        fields = [
            "name",
            "description",
            "objectives",
            "country",
            "category",
            "logo",
            "max_members",
        ]

        widgets = {
            "name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter team name"
            }),
            "description": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": "Describe your team"
            }),
            "objectives": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "What does your team intend to achieve?"
            }),
            "country": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter country"
            }),
            "category": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "e.g. Technology, Agriculture, Business"
            }),
            "logo": forms.ClearableFileInput(attrs={
                "class": "form-control"
            }),
            "max_members": forms.NumberInput(attrs={
                "class": "form-control",
                "min": 2,
                "max": 100
            }),
        }

    def clean_max_members(self):
        max_members = self.cleaned_data["max_members"]

        if max_members < 2:
            raise forms.ValidationError(
                "A team must allow at least two members."
            )

        if max_members > 100:
            raise forms.ValidationError(
                "A team cannot have more than 100 members."
            )

        return max_members

from django import forms
from django.contrib.auth import get_user_model

User = get_user_model()


class TeamInvitationForm(forms.Form):
    email = forms.EmailField(
        label="Registered user's email address",
        widget=forms.EmailInput(attrs={
            "class": "form-control",
            "placeholder": "Enter the user's registered email",
        })
    )

    message = forms.CharField(
        required=False,
        max_length=500,
        widget=forms.Textarea(attrs={
            "class": "form-control",
            "rows": 3,
            "placeholder": "Write an optional invitation message",
        })
    )

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()

        invitee = User.objects.filter(email__iexact=email).first()

        if invitee is None:
            raise forms.ValidationError(
                "No registered YCP user was found with this email address."
            )

        self.cleaned_data["invitee"] = invitee
        return email
