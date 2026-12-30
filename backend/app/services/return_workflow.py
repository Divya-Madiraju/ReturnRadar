"""10-stage return lifecycle state machine, transition rules, and timeline tracker."""

from datetime import UTC, datetime
from decimal import Decimal

from app.core.exceptions import DomainValidationError
from app.models.returns import RETURN_STATUSES, ReturnRequest

ALLOWED_RETURN_TRANSITIONS: dict[str, set[str]] = {
    "Requested": {"Under Review", "Approved", "Rejected"},
    "Under Review": {"Approved", "Rejected"},
    "Approved": {"Pickup Scheduled", "Received", "Refund Processing", "Rejected"},
    "Rejected": {"Completed"},
    "Pickup Scheduled": {"In Transit", "Received"},
    "In Transit": {"Received"},
    "Received": {"Inspection Pending", "Refund Processing", "Completed"},
    "Inspection Pending": {"Refund Processing", "Completed", "Rejected"},
    "Refund Processing": {"Completed"},
    "Completed": set(),
}


def validate_return_transition(current_status: str, target_status: str) -> None:
    """Validate that target_status is permitted from current_status."""
    if target_status not in RETURN_STATUSES:
        raise DomainValidationError(f"Unknown return status '{target_status}'")
    allowed = ALLOWED_RETURN_TRANSITIONS.get(current_status, set())
    if target_status not in allowed:
        raise DomainValidationError(
            f"Cannot transition return from '{current_status}' to '{target_status}'"
        )


def apply_return_transition(
    request_obj: ReturnRequest,
    *,
    target_status: str,
    actor_email: str,
    note: str | None = None,
    at_time: datetime | None = None,
) -> ReturnRequest:
    """Apply validated state transition and append immutable status_history event."""
    previous = request_obj.status
    validate_return_transition(previous, target_status)

    now = at_time or datetime.now(UTC)
    request_obj.status = target_status
    if target_status == "Approved" and request_obj.approved_at is None:
        request_obj.approved_at = now
    if target_status == "Completed":
        request_obj.completed_at = now
        req_at = request_obj.requested_at
        if req_at.tzinfo is None:
            req_at = req_at.replace(tzinfo=UTC)
        hours = max(0.0, (now - req_at).total_seconds() / 3600.0)
        request_obj.processing_hours = Decimal(f"{hours:.2f}")

    history = list(request_obj.status_history or [])
    history.append(
        {
            "from_status": previous,
            "to_status": target_status,
            "changed_at": now.isoformat(),
            "changed_by": actor_email,
            "note": note,
        }
    )
    request_obj.status_history = history
    return request_obj
