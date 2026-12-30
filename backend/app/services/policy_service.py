"""Configurable return policy resolution, versioning, and eligibility validation."""

import uuid
from decimal import Decimal

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import DomainConflictError, DomainNotFoundError, DomainValidationError
from app.models.auth import User
from app.models.catalog import Product
from app.models.operations import PolicyVersion, PolicyViolation, ReturnPolicy
from app.schemas.policies import (
    PolicyEvaluationResult,
    PolicyVersionOut,
    PolicyViolationOut,
    ReturnPolicyCreate,
    ReturnPolicyOut,
    ReturnPolicyUpdate,
)


def _snapshot_policy(policy: ReturnPolicy) -> dict[str, object]:
    return {
        "name": policy.name,
        "scope": policy.scope,
        "category_id": str(policy.category_id) if policy.category_id else None,
        "product_id": str(policy.product_id) if policy.product_id else None,
        "return_window_days": policy.return_window_days,
        "allow_refund": policy.allow_refund,
        "allow_exchange": policy.allow_exchange,
        "allow_replacement": policy.allow_replacement,
        "restocking_fee_pct": str(policy.restocking_fee_pct),
        "required_condition": policy.required_condition,
        "is_active": policy.is_active,
    }


def _validate_scope(payload: ReturnPolicyCreate) -> None:
    if payload.scope == "category" and payload.category_id is None:
        raise DomainValidationError("Category-scoped policy requires category_id")
    if payload.scope == "product" and payload.product_id is None:
        raise DomainValidationError("Product-scoped policy requires product_id")
    if payload.scope == "global" and (payload.category_id or payload.product_id):
        raise DomainValidationError("Global policy cannot specify category_id or product_id")


def create_policy(
    db: Session, payload: ReturnPolicyCreate, actor: User | None = None
) -> ReturnPolicyOut:
    _validate_scope(payload)
    if db.scalar(select(ReturnPolicy).where(ReturnPolicy.name == payload.name)):
        raise DomainConflictError(f"Policy '{payload.name}' already exists")

    policy = ReturnPolicy(
        name=payload.name,
        scope=payload.scope,
        category_id=payload.category_id,
        product_id=payload.product_id,
        return_window_days=payload.return_window_days,
        allow_refund=payload.allow_refund,
        allow_exchange=payload.allow_exchange,
        allow_replacement=payload.allow_replacement,
        restocking_fee_pct=payload.restocking_fee_pct,
        required_condition=payload.required_condition,
        active_version=1,
        is_active=True,
    )
    db.add(policy)
    db.flush()

    db.add(
        PolicyVersion(
            policy_id=policy.id,
            version_number=1,
            config_snapshot=_snapshot_policy(policy),
            changed_by_user_id=actor.id if actor else None,
            change_reason=payload.change_reason or "Initial policy version",
        )
    )
    db.commit()
    db.refresh(policy)
    return ReturnPolicyOut.model_validate(policy)


def update_policy(
    db: Session,
    policy_id: uuid.UUID,
    payload: ReturnPolicyUpdate,
    actor: User | None = None,
) -> ReturnPolicyOut:
    policy = db.get(ReturnPolicy, policy_id)
    if policy is None:
        raise DomainNotFoundError("Return policy not found")

    for field in (
        "return_window_days",
        "allow_refund",
        "allow_exchange",
        "allow_replacement",
        "restocking_fee_pct",
        "required_condition",
        "is_active",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(policy, field, val)

    policy.active_version += 1
    db.add(
        PolicyVersion(
            policy_id=policy.id,
            version_number=policy.active_version,
            config_snapshot=_snapshot_policy(policy),
            changed_by_user_id=actor.id if actor else None,
            change_reason=payload.change_reason,
        )
    )
    db.commit()
    db.refresh(policy)
    return ReturnPolicyOut.model_validate(policy)


def resolve_effective_policy(db: Session, product: Product) -> ReturnPolicy | None:
    """Resolve most specific active policy: product -> category -> global."""
    prod_policy = db.scalar(
        select(ReturnPolicy)
        .where(
            ReturnPolicy.scope == "product",
            ReturnPolicy.product_id == product.id,
            ReturnPolicy.is_active.is_(True),
        )
        .order_by(desc(ReturnPolicy.updated_at))
    )
    if prod_policy:
        return prod_policy

    cat_policy = db.scalar(
        select(ReturnPolicy)
        .where(
            ReturnPolicy.scope == "category",
            ReturnPolicy.category_id == product.category_id,
            ReturnPolicy.is_active.is_(True),
        )
        .order_by(desc(ReturnPolicy.updated_at))
    )
    if cat_policy:
        return cat_policy

    return db.scalar(
        select(ReturnPolicy)
        .where(ReturnPolicy.scope == "global", ReturnPolicy.is_active.is_(True))
        .order_by(desc(ReturnPolicy.updated_at))
    )


def evaluate_return_eligibility(
    db: Session,
    *,
    product: Product,
    resolution_type: str,
    days_since_delivery: int,
    condition_reported: str = "unopened",
) -> PolicyEvaluationResult:
    """Evaluate return eligibility and violation list against effective policy."""
    policy = resolve_effective_policy(db, product)
    settings = get_settings()

    window_days = policy.return_window_days if policy else settings.default_return_window_days
    restock_pct = policy.restocking_fee_pct if policy else Decimal("0.00")
    allow_refund = policy.allow_refund if policy else True
    allow_exchange = policy.allow_exchange if policy else True
    allow_replacement = policy.allow_replacement if policy else True
    required_cond = policy.required_condition if policy else "any"

    violations: list[str] = []
    if not product.is_returnable:
        violations.append(f"Product '{product.sku}' is marked non-returnable")
    if days_since_delivery > window_days:
        violations.append(
            f"Return requested {days_since_delivery} days after delivery "
            f"exceeds {window_days}-day window"
        )
    if resolution_type == "refund" and not allow_refund:
        violations.append("Refunds are disallowed by active return policy")
    if resolution_type == "exchange" and not allow_exchange:
        violations.append("Exchanges are disallowed by active return policy")
    if resolution_type == "replacement" and not allow_replacement:
        violations.append("Replacements are disallowed by active return policy")
    if required_cond == "unopened" and condition_reported in {"opened", "used", "damaged"}:
        violations.append("Active policy requires item to be unopened")

    return PolicyEvaluationResult(
        eligible=len(violations) == 0,
        applied_policy_id=policy.id if policy else None,
        applied_policy_name=policy.name if policy else "System Default Policy",
        applied_scope=policy.scope if policy else "default",
        return_window_days=window_days,
        restocking_fee_pct=restock_pct,
        violations=violations,
    )


def record_policy_violation(
    db: Session,
    *,
    return_request_id: uuid.UUID,
    policy_id: uuid.UUID | None,
    violation_type: str,
    details: str,
    severity: str = "medium",
) -> PolicyViolation:
    violation = PolicyViolation(
        return_request_id=return_request_id,
        policy_id=policy_id,
        violation_type=violation_type,
        severity=severity,
        details=details,
    )
    db.add(violation)
    return violation


def list_policies(db: Session) -> list[ReturnPolicyOut]:
    rows = db.scalars(select(ReturnPolicy).order_by(ReturnPolicy.scope, ReturnPolicy.name)).all()
    return [ReturnPolicyOut.model_validate(r) for r in rows]


def list_policy_versions(db: Session, policy_id: uuid.UUID) -> list[PolicyVersionOut]:
    if db.get(ReturnPolicy, policy_id) is None:
        raise DomainNotFoundError("Return policy not found")
    rows = db.scalars(
        select(PolicyVersion)
        .where(PolicyVersion.policy_id == policy_id)
        .order_by(desc(PolicyVersion.version_number))
    ).all()
    return [PolicyVersionOut.model_validate(r) for r in rows]


def list_policy_violations(db: Session) -> list[PolicyViolationOut]:
    rows = db.scalars(
        select(PolicyViolation).order_by(desc(PolicyViolation.created_at))
    ).all()
    return [PolicyViolationOut.model_validate(r) for r in rows]
