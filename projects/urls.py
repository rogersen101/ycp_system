
from django.urls import path
from . import views

app_name = "projects"

urlpatterns = [

    path(
        "",
        views.project_list,
        name="project_list"
    ),

    path(
        "create/",
        views.project_create,
        name="project_create"
    ),
    path(
    "reports/",
    views.project_report,
    name="project_report"
),

    path(
        "<uuid:pk>/",
        views.project_detail,
        name="project_detail"
    ),

    path(
        "<uuid:pk>/edit/",
        views.project_update,
        name="project_update"
    ),

    path(
        "<uuid:pk>/milestones/create/",
        views.milestone_create,
        name="milestone_create"
    ),

    path(
        "<uuid:pk>/milestones/<uuid:milestone_id>/edit/",
        views.milestone_update,
        name="milestone_update"
    ),

    path(
        "<uuid:pk>/tasks/create/",
        views.task_create,
        name="task_create"
    ),

    path(
        "<uuid:pk>/tasks/<uuid:task_id>/edit/",
        views.task_update,
        name="task_update"    
    ),
    
]
