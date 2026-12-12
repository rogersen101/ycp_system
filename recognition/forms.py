from django import forms
from .models import Achievement, Certificate, PointTransaction


class AchievementForm(forms.ModelForm):
    class Meta:
        model = Achievement
        fields = ["name", "description", "category", "icon", "points", "is_active"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class AwardAchievementForm(forms.Form):
    user = forms.ModelChoiceField(queryset=None)
    achievement = forms.ModelChoiceField(queryset=Achievement.objects.filter(is_active=True))
    reason = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 2}))

    def __init__(self, *args, **kwargs):
        user_model = kwargs.pop("user_model")
        super().__init__(*args, **kwargs)
        self.fields["user"].queryset = user_model.objects.filter(is_active=True).order_by("email")


class AwardPointsForm(forms.Form):
    user = forms.ModelChoiceField(queryset=None)
    points = forms.IntegerField(min_value=1, max_value=100000)
    reason = forms.CharField(max_length=255)

    def __init__(self, *args, **kwargs):
        user_model = kwargs.pop("user_model")
        super().__init__(*args, **kwargs)
        self.fields["user"].queryset = user_model.objects.filter(is_active=True).order_by("email")


class CertificateForm(forms.ModelForm):
    class Meta:
        model = Certificate
        fields = ["user", "title", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        user_model = kwargs.pop("user_model")
        super().__init__(*args, **kwargs)
        self.fields["user"].queryset = user_model.objects.filter(is_active=True).order_by("email")
