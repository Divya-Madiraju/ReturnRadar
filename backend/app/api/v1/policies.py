"""Return policy configuration, version history, eligibility check, and violation routes."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import DomainNotFoundError
from app.core.rbac import require_permissions
from app.models.auth import User
from app.models.catalog import Product
from app.models.operations import PolicyViolation
from app.schemas.policies import (
    PolicyEvaluationRequest,
    PolicyEvaluationResult,
    PolicyVersionOut,
    PolicyViolationOut,
    ReturnPolicyCreate,
    ReturnPolicyOut,
    ReturnPolicyUpdate,
)
from app.services import policy_service
from app.services.auth_service import record_audit_event

router = APIRouter(prefix="/policies", tags=["return_policies"])


@router.get("", response_model=list[ReturnPolicyOut])
def get_policies(
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> list[ReturnPolicyOut]:
    return policy_service.list_policies(db)


@router.post("", response_model=ReturnPolicyOut, status_code=201)
def post_policy(
    payload: ReturnPolicyCreate,
    actor: User = Depends(require_permissions("policies:admin")),
    db: Session = Depends(get_db),
) -> ReturnPolicyOut:
    created = policy_service.create_policy(db, payload, actor=actor)
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="policy.created",
        entity_type="return_policy",
        entity_id=str(created.id),
        details={"name": created.name, "scope": created.scope},
    )
    db.commit()
    return created


@router.patch("/{policy_id}", response_model=ReturnPolicyOut)
def patch_policy(
    policy_id: uuid.UUID,
    payload: ReturnPolicyUpdate,
    actor: User = Depends(require_permissions("policies:admin")),
    db: Session = Depends(get_db),
) -> ReturnPolicyOut:
    updated = policy_service.update_policy(db, policy_id, payload, actor=actor)
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="policy.updated",
        entity_type="return_policy",
        entity_id=str(updated.id),
        details={"version": updated.active_version, "reason": payload.change_reason},
    )
    db.commit()
    return updated


@router.get("/{policy_id}/versions", response_model=list[PolicyVersionOut])
def get_policy_versions(
    policy_id: uuid.UUID,
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> list[PolicyVersionOut]:
    return policy_service.list_policy_versions(db, policy_id)


@router.post("/evaluate", response_model=PolicyEvaluationResult)
def evaluate_policy(
    payload: PolicyEvaluationRequest,
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> PolicyEvaluationResult:
    product = db.get(Product, payload.product_id)
    if product is None:
        raise DomainNotFoundError("Product not found")
    return policy_service.evaluate_return_eligibility(
        db,
        product=product,
        resolution_type=payload.resolution_type,
        days_since_delivery=payload.days_since_delivery,
        condition_reported=payload.condition_reported,
    )


@router.get("/violations", response_model=list[PolicyViolationOut])
def get_policy_violations(
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> list[PolicyViolationOut]:
    return policy_service.list_policy_violations(db)


@router.patch("/violations/{violation_id}/resolve", response_model=PolicyViolationOut)
def resolve_policy_violation(
    violation_id: uuid.UUID,
    actor: User = Depends(require_permissions("policies:admin")),
    db: Session = Depends(get_db),
) -> PolicyViolationOut:
    violation = db.get(PolicyViolation, violation_id)
    if violation is None:
        raise DomainNotFoundError("Policy violation not found")
    violation.resolved = True
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="policy.violation_resolved",
        entity_type="policy_violation",
        entity_id=str(violation.id),
    )
    db.commit()
    db.refresh(violation)
    return PolicyViolationOut.model_validate(violation)
