
from django.urls import path
from . import views

app_name = "teams"

urlpatterns = [
    path("", views.team_list, name="team_list"),
    path("create/", views.create_team, name="create_team"),
    path("<uuid:pk>/", views.team_detail, name="team_detail"),

    # Invitations
    path("<uuid:pk>/invite/", views.invite_member, name="invite_member"),
    path("invitations/", views.my_invitations, name="my_invitations"),
    path(
        "invitations/<uuid:invitation_id>/accept/",
        views.accept_invitation,
        name="accept_invitation",
    ),
    path(
        "invitations/<uuid:invitation_id>/reject/",
        views.reject_invitation,
        name="reject_invitation",
    ),

    # Membership management
    path(
        "<uuid:pk>/members/<uuid:user_id>/remove/",
        views.remove_member,
        name="remove_member",
    ),
    path("<uuid:pk>/leave/", views.leave_team, name="leave_team"),
]