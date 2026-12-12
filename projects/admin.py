
from django.contrib import admin
from .models import Project, ProjectMilestone, ProjectTask


class ProjectMilestoneInline(admin.TabularInline):
    model = ProjectMilestone
    extra = 1


class ProjectTaskInline(admin.TabularInline):
    model = ProjectTask
    extra = 1


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "team",
        "project_manager",
        "status",
        "progress",
        "start_date",
        "end_date",
    )

    list_filter = ("status", "team")
    search_fields = ("title", "description")
    inlines = [ProjectMilestoneInline, ProjectTaskInline]


@admin.register(ProjectMilestone)
class ProjectMilestoneAdmin(admin.ModelAdmin):
    list_display = ("title", "project", "due_date", "status")
    list_filter = ("status",)


@admin.register(ProjectTask)
class ProjectTaskAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "project",
        "assigned_to",
        "priority",
        "status",
        "due_date",
    )
    list_filter = ("status", "priority")
    search_fields = ("title", "description")

