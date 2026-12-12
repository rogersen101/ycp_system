from django.db import transaction
from django.db.models import Sum
from .models import Achievement, UserAchievement, PointTransaction


def get_user_points(user):
    """Return the user's net point balance."""
    return PointTransaction.objects.filter(user=user).aggregate(
        total=Sum("points")
    )["total"] or 0


@transaction.atomic
def award_achievement(*, user, achievement, awarded_by=None, reason=""):
    """Award an achievement once and create its point transaction once."""
    achievement = Achievement.objects.select_for_update().get(pk=achievement.pk, is_active=True)
    award, created = UserAchievement.objects.get_or_create(
        user=user,
        achievement=achievement,
        defaults={"awarded_by": awarded_by, "reason": reason},
    )
    if created and achievement.points > 0:
        PointTransaction.objects.create(
            user=user,
            transaction_type=PointTransaction.TransactionType.EARNED,
            points=achievement.points,
            reason=f"Achievement awarded: {achievement.name}",
            reference=str(award.pk),
            awarded_by=awarded_by,
        )
    return award, created


@transaction.atomic
def award_points(*, user, points, reason, awarded_by=None, reference=""):
    if not isinstance(points, int) or points < 1:
        raise ValueError("Points must be a positive whole number.")
    return PointTransaction.objects.create(
        user=user,
        transaction_type=PointTransaction.TransactionType.EARNED,
        points=points,
        reason=reason,
        reference=reference,
        awarded_by=awarded_by,
    )


@transaction.atomic
def award_points_once(*, user, points, reason, awarded_by=None, reference=""):
    """Create an earned-points transaction once for a non-empty reference.

    Returns (transaction, created). The database constraint protects against
    duplicate awards from concurrent requests.
    """
    if not isinstance(points, int) or isinstance(points, bool) or points < 1:
        raise ValueError("Points must be a positive whole number.")
    if not reference:
        raise ValueError("A reference is required for an idempotent points award.")

    point_transaction, created = PointTransaction.objects.get_or_create(
        user=user,
        transaction_type=PointTransaction.TransactionType.EARNED,
        reference=reference,
        defaults={
            "points": points,
            "reason": reason,
            "awarded_by": awarded_by,
        },
    )
    return point_transaction, created
