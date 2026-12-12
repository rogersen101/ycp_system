from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .models import SyncOperation
from .services import process_pending_operations


@login_required
@require_http_methods(["GET", "POST"])
def sync_dashboard(request):
    if request.method == "POST":
        results = process_pending_operations(user=request.user, limit=20)
        synced = sum(1 for item in results if item.status == "synced")
        conflicts = sum(1 for item in results if item.status == "conflict")
        failed = sum(1 for item in results if item.status == "failed")
        messages.success(
            request,
            f"Synchronisation checked {len(results)} operation(s): "
            f"{synced} completed, {conflicts} conflict(s), {failed} failed."
        )
        return redirect("sync_dashboard")

    counts = {
        row["status"]: row["total"]
        for row in SyncOperation.objects.filter(user=request.user)
        .values("status")
        .annotate(total=Count("id"))
    }
    status_values = [choice[0] for choice in SyncOperation.STATUS_CHOICES]
    for status_value in status_values:
        counts.setdefault(status_value, 0)

    operations = SyncOperation.objects.filter(user=request.user).order_by("-created_at")[:50]

    context = {
        "sync_counts": counts,
        "sync_operations": operations,
        "total_operations": sum(counts.values()),
        "pending_count": counts.get("pending", 0),
    }
    return render(request, "sync/dashboard.html", context)
