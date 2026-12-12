
from django.contrib import admin

from .models import Team, TeamMembership, TeamInvitation


class TeamMembershipInline(admin.TabularInline):
    model = TeamMembership
    extra = 0


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "country",
        "category",
        "created_by",
        "status",
        "created_at",
    )

    list_filter = ("status", "country", "category")
    search_fields = ("name", "description", "created_by__email")
    readonly_fields = ("id", "created_at", "updated_at")

    inlines = [TeamMembershipInline]


@admin.register(TeamMembership)
class TeamMembershipAdmin(admin.ModelAdmin):
    list_display = ("team", "user", "role", "status", "joined_at")
    list_filter = ("role", "status")
    search_fields = ("team__name", "user__email", "user__full_name")


@admin.register(TeamInvitation)
class TeamInvitationAdmin(admin.ModelAdmin):
    list_display = (
        "team",
        "invitee",
        "invited_by",
        "status",
        "expires_at",
        "created_at",
    )

    list_filter = ("status",)
    search_fields = ("team__name", "invitee__email")
    readonly_fields = ("id", "created_at", "responded_at")
