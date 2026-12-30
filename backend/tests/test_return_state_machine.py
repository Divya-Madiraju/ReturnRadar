"""Unit tests for the 10-stage return lifecycle state machine."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.core.exceptions import DomainValidationError
from app.models.returns import RETURN_STATUSES, ReturnRequest
from app.services.return_workflow import (
    ALLOWED_RETURN_TRANSITIONS,
    apply_return_transition,
    validate_return_transition,
)


def test_all_10_statuses_mapped_in_state_machine() -> None:
    assert set(ALLOWED_RETURN_TRANSITIONS.keys()) == set(RETURN_STATUSES)


def test_valid_full_return_lifecycle_transitions() -> None:
    start = datetime.now(UTC) - timedelta(hours=36)
    req = ReturnRequest(
        return_number="RR-1001",
        order_id=uuid.uuid4(),
        customer_id=uuid.uuid4(),
        status="Requested",
        resolution_type="refund",
        requested_at=start,
    )

    steps = [
        "Under Review",
        "Approved",
        "Pickup Scheduled",
        "In Transit",
        "Received",
        "Inspection Pending",
        "Refund Processing",
        "Completed",
    ]
    for idx, step in enumerate(steps):
        apply_return_transition(
            req,
            target_status=step,
            actor_email="agent@returnradar.io",
            note=f"Step {idx + 1}",
            at_time=start + timedelta(hours=4 * (idx + 1)),
        )

    assert req.status == "Completed"
    assert req.approved_at is not None
    assert req.completed_at is not None
    assert req.processing_hours == Decimal("32.00")
    assert len(req.status_history or []) == len(steps)


def test_invalid_return_transitions_raise_validation_error() -> None:
    with pytest.raises(DomainValidationError):
        validate_return_transition("Requested", "Completed")
    with pytest.raises(DomainValidationError):
        validate_return_transition("Completed", "Requested")
    with pytest.raises(DomainValidationError):
        validate_return_transition("Requested", "BogusStatus")
