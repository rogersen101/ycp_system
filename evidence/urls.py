
from django.urls import path

from . import views

app_name = "evidence"

urlpatterns = [

    path(
        "",
        views.evidence_list,
        name="evidence_list"
    ),

    path(
        "my-evidence/",
        views.my_evidence,
        name="my_evidence"
    ),

    path(
        "submit/",
        views.evidence_create,
        name="evidence_create"
    ),
     path(
        "review-queue/",
        views.evidence_review_queue,
        name="evidence_review_queue"
    ),

    path(
        "<uuid:evidence_id>/resubmit/",
        views.evidence_resubmit,
        name="evidence_resubmit"
    ),


    path(
        "<uuid:evidence_id>/",
        views.evidence_detail,
        name="evidence_detail"
    ),

    path(
        "<uuid:evidence_id>/review/",
        views.evidence_review,
        name="evidence_review"
    ),

    path(
        "<uuid:evidence_id>/download/",
        views.evidence_download,
        name="evidence_download"
    ),
]
