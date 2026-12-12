
from django.contrib import admin

from .models import Evidence, EvidenceReview


class EvidenceReviewInline(admin.TabularInline):
    model = EvidenceReview
    extra = 0
    readonly_fields = ("reviewed_at",)


@admin.register(Evidence)
class EvidenceAdmin(admin.ModelAdmin):

    list_display = (
        "title",
        "project",
        "submitted_by",
        "evidence_type",
        "status",
        "submission_date",
    )

    list_filter = (
        "status",
        "evidence_type",
        "submission_date",
    )

    search_fields = (
        "title",
        "description",
    )

    readonly_fields = (
        "submission_date",
        "updated_at",
    )

    inlines = [EvidenceReviewInline]


@admin.register(EvidenceReview)
class EvidenceReviewAdmin(admin.ModelAdmin):

    list_display = (
        "evidence",
        "reviewer",
        "decision",
        "reviewed_at",
    )

    list_filter = (
        "decision",
        "reviewed_at",
    )

    search_fields = (
        "evidence__title",
        "comments",
    )

    readonly_fields = ("reviewed_at",)

