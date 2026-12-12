from datetime import datetime

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .models import SyncOperation


class SyncConflict(Exception):
    """Raised when a queued change is stale or no longer applicable."""


class SyncRejected(Exception):
    """Raised when an operation is invalid or not authorised."""


def register_operation(*, user, operation_id, operation_type, payload):
    """Idempotently queue an operation for the authenticated user."""
    existing = SyncOperation.objects.filter(
        user=user, operation_id=operation_id
    ).first()
    if existing:
        return existing, False

    try:
        with transaction.atomic():
            operation = SyncOperation.objects.create(
                user=user,
                operation_id=operation_id,
                operation_type=operation_type,
                payload=payload,
            )
        return operation, True
    except Exception as exc:
        # Recover only from a uniqueness race; re-raise unrelated database errors.
        existing = SyncOperation.objects.filter(
            user=user, operation_id=operation_id
        ).first()
        if existing:
            return existing, False
        raise exc


def _require_payload_keys(payload, required):
    if not isinstance(payload, dict):
        raise SyncRejected("The operation payload must be a JSON object.")
    if set(payload.keys()) != set(required):
        raise SyncRejected(
            "Payload must contain exactly these fields: "
            + ", ".join(required)
        )


def _complete_enrolment(operation):
    from learning.models import Enrolment

    payload = operation.payload
    _require_payload_keys(payload, {"enrolment_id"})

    try:
        enrolment = Enrolment.objects.select_for_update().get(
            pk=payload["enrolment_id"],
            participant=operation.user,
        )
    except (Enrolment.DoesNotExist, ValueError, TypeError):
        raise SyncRejected("The enrolment was not found for this participant.")

    if enrolment.status == Enrolment.Status.COMPLETED:
        return "Enrolment was already completed."

    if enrolment.status != Enrolment.Status.ACTIVE:
        raise SyncConflict("Only an active enrolment can be completed.")

    enrolment.status = Enrolment.Status.COMPLETED
    enrolment.completed_at = timezone.now()
    enrolment.save(update_fields=["status", "completed_at"])
    return "Enrolment marked as completed."


def _update_assigned_task_status(operation):
    from projects.models import ProjectTask

    payload = operation.payload
    _require_payload_keys(payload, {"task_id", "status", "expected_updated_at"})

    try:
        task = ProjectTask.objects.select_for_update().select_related(
            "project"
        ).get(
            pk=payload["task_id"],
            assigned_to=operation.user,
        )
    except (ProjectTask.DoesNotExist, ValueError, TypeError):
        raise SyncRejected("The task was not found or is not assigned to this user.")

    requested_status = payload["status"]
    valid_statuses = {choice[0] for choice in ProjectTask.STATUS_CHOICES}
    if requested_status not in valid_statuses:
        raise SyncRejected("The requested task status is invalid.")

    expected_value = payload["expected_updated_at"]
    if not isinstance(expected_value, str):
        raise SyncRejected("expected_updated_at must be an ISO-8601 datetime.")

    expected_updated_at = parse_datetime(expected_value)
    if expected_updated_at is None or timezone.is_naive(expected_updated_at):
        raise SyncRejected(
            "expected_updated_at must include a timezone, for example +03:00 or Z."
        )

    if task.updated_at != expected_updated_at:
        raise SyncConflict(
            "This task changed on the server after it was downloaded. "
            "Refresh the task before submitting another update."
        )

    if task.status == requested_status:
        return "Task already has the requested status."

    task.status = requested_status
    task.save(update_fields=["status", "updated_at"])
    task.project.update_progress()
    return "Assigned task status updated."


OPERATION_HANDLERS = {
    "learning.complete_enrolment": _complete_enrolment,
    "projects.update_assigned_task_status": _update_assigned_task_status,
}


def process_one_operation(*, user, operation_id):
    """
    Process one queued operation belonging to user.

    Each operation is isolated in its own transaction. The operation row is
    locked while processing. Only explicitly registered server-side handlers
    can apply changes; client payloads are never executed as code.
    """
    with transaction.atomic():
        try:
            operation = SyncOperation.objects.select_for_update().get(
                user=user,
                operation_id=operation_id,
            )
        except SyncOperation.DoesNotExist:
            return None

        if operation.status == "synced":
            return operation

        if operation.status in {"conflict", "failed"}:
            return operation

        operation.status = "processing"
        operation.error_message = ""
        operation.save(update_fields=["status", "error_message"])

        handler = OPERATION_HANDLERS.get(operation.operation_type)
        if handler is None:
            operation.status = "failed"
            operation.error_message = "Unsupported operation type."
            operation.processed_at = timezone.now()
            operation.save(update_fields=["status", "error_message", "processed_at"])
            return operation

        try:
            # A savepoint ensures partial handler writes roll back on failure.
            with transaction.atomic():
                handler(operation)
        except SyncConflict as exc:
            operation.status = "conflict"
            operation.error_message = str(exc)
        except (SyncRejected, ValidationError, ValueError, TypeError) as exc:
            operation.status = "failed"
            operation.error_message = str(exc)
        except Exception:
            # Do not expose internal exception details to the client.
            operation.status = "failed"
            operation.error_message = (
                "The server could not process this operation. "
                "Contact the platform administrator if the problem continues."
            )
        else:
            operation.status = "synced"
            operation.error_message = ""

        operation.processed_at = timezone.now()
        operation.save(
            update_fields=["status", "error_message", "processed_at"]
        )
        return operation


def process_pending_operations(*, user, limit=20):
    """Process a bounded batch of the current user's pending operations."""
    limit = max(1, min(int(limit), 20))
    operation_ids = list(
        SyncOperation.objects.filter(user=user, status="pending")
        .order_by("created_at")
        .values_list("operation_id", flat=True)[:limit]
    )

    results = []
    for operation_id in operation_ids:
        result = process_one_operation(user=user, operation_id=operation_id)
        if result is not None:
            results.append(result)
    return results
