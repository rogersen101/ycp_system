from django.urls import path
from . import views

app_name = "recognition"

urlpatterns = [
    path("", views.recognition_dashboard, name="recognition_dashboard"),
    path("achievements/", views.achievement_list, name="achievement_list"),
    path("leaderboard/", views.leaderboard, name="leaderboard"),
    path("certificates/", views.certificate_list, name="certificate_list"),
    path("certificates/<uuid:certificate_id>/download/", views.download_certificate_pdf, name="download_certificate_pdf"),
    path("verify/<uuid:certificate_id>/", views.verify_certificate, name="verify_certificate"),
    path("manage/achievements/", views.manage_achievements, name="manage_achievements"),
    path("manage/achievements/create/", views.create_achievement, name="create_achievement"),
    path("manage/achievements/award/", views.award_achievement_view, name="award_achievement"),
    path("manage/points/award/", views.award_points_view, name="award_points"),
    path("manage/certificates/issue/", views.issue_certificate, name="issue_certificate"),
]
