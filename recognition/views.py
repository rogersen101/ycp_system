import uuid
from io import BytesIO

import qrcode
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Case, F, IntegerField, Sum, When
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle

from .forms import AchievementForm, AwardAchievementForm, AwardPointsForm, CertificateForm
from .models import Achievement, UserAchievement, PointTransaction, Certificate
from .services import award_achievement, award_points


def can_manage_recognition(user):
    return user.is_authenticated and (
        user.is_superuser or user.is_staff
        or getattr(user, "role", "") in {"admin", "facilitator"}
    )


def points_expression():
    return Sum(Case(
        When(point_transactions__transaction_type=PointTransaction.TransactionType.REDEMPTION,
             then=F("point_transactions__points") * -1),
        default=F("point_transactions__points"),
        output_field=IntegerField(),
    ))


def users_with_net_points(queryset):
    return queryset.annotate(total_points=points_expression())


@login_required
def recognition_dashboard(request):
    user = request.user
    achievements = UserAchievement.objects.filter(user=user).select_related("achievement")
    certificates = Certificate.objects.filter(user=user, status=Certificate.Status.ISSUED)
    transactions = PointTransaction.objects.filter(user=user).order_by("-created_at")[:10]
    total_points = PointTransaction.objects.filter(user=user).aggregate(
        total=Sum(Case(
            When(transaction_type=PointTransaction.TransactionType.REDEMPTION, then=F("points") * -1),
            default=F("points"), output_field=IntegerField(),
        ))
    )["total"] or 0
    User = get_user_model()
    participants = User.objects.filter(is_active=True, role__in=["participant", "team_lead"])
    ranked = list(users_with_net_points(participants).order_by("-total_points", "email"))
    my_rank = next((position for position, person in enumerate(ranked, start=1) if person.pk == user.pk), None)
    return render(request, "recognition/dashboard.html", {
        "total_points": total_points, "achievements": achievements,
        "achievement_count": achievements.count(), "certificates": certificates,
        "certificate_count": certificates.count(), "recent_transactions": transactions,
        "my_rank": my_rank,
    })


@login_required
def achievement_list(request):
    earned_ids = UserAchievement.objects.filter(user=request.user).values_list("achievement_id", flat=True)
    achievements = Achievement.objects.filter(is_active=True).order_by("category", "name")
    return render(request, "recognition/achievements.html", {
        "achievements": achievements, "earned_ids": set(earned_ids),
    })


@login_required
def leaderboard(request):
    User = get_user_model()
    participants = User.objects.filter(is_active=True, role__in=["participant", "team_lead"])
    ranked_users = list(users_with_net_points(participants).order_by("-total_points", "email")[:50])
    for position, person in enumerate(ranked_users, start=1):
        person.rank = position
    my_rank = next((person.rank for person in ranked_users if person.pk == request.user.pk), None)
    return render(request, "recognition/leaderboard.html", {"ranked_users": ranked_users, "my_rank": my_rank})


@login_required
def certificate_list(request):
    certificates = Certificate.objects.filter(user=request.user, status=Certificate.Status.ISSUED)
    return render(request, "recognition/certificates.html", {"certificates": certificates})


@login_required
@user_passes_test(can_manage_recognition)
def manage_achievements(request):
    return render(request, "recognition/manage_achievements.html", {
        "achievements": Achievement.objects.all(),
        "achievement_form": AwardAchievementForm(user_model=get_user_model()),
        "points_form": AwardPointsForm(user_model=get_user_model()),
    })


@login_required
@user_passes_test(can_manage_recognition)
def create_achievement(request):
    form = AchievementForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Achievement created successfully.")
        return redirect("recognition:manage_achievements")
    return render(request, "recognition/achievement_form.html", {"form": form})


@login_required
@user_passes_test(can_manage_recognition)
@require_POST
def award_achievement_view(request):
    form = AwardAchievementForm(request.POST, user_model=get_user_model())
    if form.is_valid():
        _, created = award_achievement(
            user=form.cleaned_data["user"], achievement=form.cleaned_data["achievement"],
            awarded_by=request.user, reason=form.cleaned_data["reason"],
        )
        messages.success(request, "Achievement awarded." if created else "This user already has that achievement.")
    else:
        messages.error(request, "Please correct the award form and try again.")
    return redirect("recognition:manage_achievements")


@login_required
@user_passes_test(can_manage_recognition)
@require_POST
def award_points_view(request):
    form = AwardPointsForm(request.POST, user_model=get_user_model())
    if form.is_valid():
        award_points(user=form.cleaned_data["user"], points=form.cleaned_data["points"],
                     reason=form.cleaned_data["reason"], awarded_by=request.user)
        messages.success(request, "Points awarded successfully.")
    else:
        messages.error(request, "Please check the points form.")
    return redirect("recognition:recognition_dashboard")


@login_required
@user_passes_test(can_manage_recognition)
def issue_certificate(request):
    form = CertificateForm(request.POST or None, user_model=get_user_model())
    if request.method == "POST" and form.is_valid():
        certificate = form.save(commit=False)
        certificate.issued_by = request.user
        certificate.certificate_number = f"YCP-{uuid.uuid4().hex[:12].upper()}"
        certificate.save()
        messages.success(request, f"Certificate {certificate.certificate_number} issued.")
        return redirect("recognition:certificate_list")
    return render(request, "recognition/certificate_form.html", {"form": form})


@login_required
def download_certificate_pdf(request, certificate_id):
    certificate = get_object_or_404(Certificate.objects.select_related("user", "issued_by"), pk=certificate_id)
    if certificate.user_id != request.user.pk and not can_manage_recognition(request.user):
        raise Http404("Certificate not found.")

    verify_url = request.build_absolute_uri(
        redirect("recognition:verify_certificate", certificate_id=certificate.pk).url
    )
    qr_buffer = BytesIO()
    qr = qrcode.make(verify_url)
    qr.save(qr_buffer, format="PNG")
    qr_buffer.seek(0)

    pdf_buffer = BytesIO()
    doc = SimpleDocTemplate(
        pdf_buffer, pagesize=landscape(A4),
        rightMargin=25*mm, leftMargin=25*mm, topMargin=18*mm, bottomMargin=18*mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("CertTitle", parent=styles["Title"], fontName="Times-Bold",
                                 fontSize=28, leading=34, alignment=TA_CENTER, textColor=colors.HexColor("#17365D"))
    body_style = ParagraphStyle("CertBody", parent=styles["BodyText"], fontName="Times-Roman",
                                fontSize=16, leading=24, alignment=TA_CENTER)
    name_style = ParagraphStyle("CertName", parent=title_style, fontSize=25, leading=31,
                                textColor=colors.HexColor("#111111"))
    story = [
        Spacer(1, 8*mm),
        Paragraph("YOUTHCONNECT PLATFORM", styles["Heading2"]),
        Spacer(1, 5*mm),
        Paragraph("CERTIFICATE OF ACHIEVEMENT", title_style),
        Spacer(1, 12*mm),
        Paragraph("This certificate is proudly presented to", body_style),
        Spacer(1, 5*mm),
        Paragraph(certificate.user.get_full_name() or certificate.user.email, name_style),
        Spacer(1, 5*mm),
        Paragraph(certificate.title, title_style),
        Spacer(1, 5*mm),
    ]
    if certificate.description:
        story.extend([Paragraph(certificate.description, body_style), Spacer(1, 5*mm)])
    story.extend([
        Paragraph(f"Issued on {certificate.issued_at.strftime('%d %B %Y')}", body_style),
        Spacer(1, 6*mm),
        Paragraph(f"Certificate No: {certificate.certificate_number}", styles["Normal"]),
        Spacer(1, 4*mm),
        Image(qr_buffer, width=25*mm, height=25*mm),
        Paragraph("Scan to verify this certificate", styles["Normal"]),
    ])
    doc.build(story)
    response = HttpResponse(pdf_buffer.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{certificate.certificate_number}.pdf"'
    response["Cache-Control"] = "private, no-store"
    return response


def verify_certificate(request, certificate_id):
    certificate = Certificate.objects.filter(pk=certificate_id).select_related("user").first()
    if certificate is None:
        return render(request, "recognition/verify_certificate.html", {"certificate": None, "verification_status": "not_found"})
    status = "valid" if certificate.status == Certificate.Status.ISSUED else "revoked"
    return render(request, "recognition/verify_certificate.html", {
        "certificate": certificate, "verification_status": status,
    })
