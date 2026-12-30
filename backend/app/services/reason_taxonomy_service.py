"""Standardized 14-category return reason taxonomy and keyword classifier."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import DomainConflictError
from app.models.returns import ReturnReason
from app.schemas.reasons import (
    ReasonClassifyResponse,
    ReturnReasonCreate,
    ReturnReasonOut,
)

DEFAULT_RETURN_REASONS: list[dict[str, object]] = [
    {
        "code": "product_damaged",
        "name": "Product damaged",
        "category_group": "fulfillment_damage",
        "owner_domain": "logistics",
        "is_preventable": True,
        "description": "Item arrived cracked, dented, scratched, or physically broken.",
    },
    {
        "code": "incorrect_product",
        "name": "Incorrect product delivered",
        "category_group": "fulfillment_error",
        "owner_domain": "warehouse",
        "is_preventable": True,
        "description": "Wrong SKU or item picked and packed for the shipment.",
    },
    {
        "code": "wrong_size",
        "name": "Wrong size",
        "category_group": "fit_and_sizing",
        "owner_domain": "merchandising",
        "is_preventable": True,
        "description": "Ordered size did not fit as expected or sizing chart was inaccurate.",
    },
    {
        "code": "wrong_color",
        "name": "Wrong color",
        "category_group": "catalog_mismatch",
        "owner_domain": "merchandising",
        "is_preventable": True,
        "description": "Color delivered did not match product imagery or variant selection.",
    },
    {
        "code": "not_as_described",
        "name": "Product not as described",
        "category_group": "catalog_mismatch",
        "owner_domain": "merchandising",
        "is_preventable": True,
        "description": "Specifications, material, or features differed from product listing.",
    },
    {
        "code": "poor_quality",
        "name": "Poor product quality",
        "category_group": "quality",
        "owner_domain": "supplier",
        "is_preventable": True,
        "description": "Craftsmanship, material durability, or finish failed expectations.",
    },
    {
        "code": "missing_accessories",
        "name": "Missing accessories",
        "category_group": "fulfillment_error",
        "owner_domain": "warehouse",
        "is_preventable": True,
        "description": "Cables, manuals, fasteners, or bundled components were absent.",
    },
    {
        "code": "late_delivery",
        "name": "Late delivery",
        "category_group": "delivery",
        "owner_domain": "logistics",
        "is_preventable": True,
        "description": "Parcel arrived past promised delivery SLA or event deadline.",
    },
    {
        "code": "duplicate_order",
        "name": "Duplicate order",
        "category_group": "customer_behavior",
        "owner_domain": "customer_experience",
        "is_preventable": False,
        "description": "Customer accidentally placed the same order more than once.",
    },
    {
        "code": "changed_mind",
        "name": "Customer changed mind",
        "category_group": "customer_behavior",
        "owner_domain": "customer_experience",
        "is_preventable": False,
        "description": "Buyer remorse or item no longer needed.",
    },
    {
        "code": "compatibility_issue",
        "name": "Compatibility problems",
        "category_group": "technical_fit",
        "owner_domain": "merchandising",
        "is_preventable": True,
        "description": "Hardware, software, or connector incompatibility with buyer setup.",
    },
    {
        "code": "defective_product",
        "name": "Defective product",
        "category_group": "quality",
        "owner_domain": "supplier",
        "is_preventable": True,
        "description": "Item malfunctioned, dead on arrival, or failed functional test.",
    },
    {
        "code": "packaging_issue",
        "name": "Packaging issues",
        "category_group": "fulfillment_damage",
        "owner_domain": "warehouse",
        "is_preventable": True,
        "description": "Torn box, inadequate cushioning, or tampered seal upon arrival.",
    },
    {
        "code": "other",
        "name": "Other reasons",
        "category_group": "other",
        "owner_domain": "operations",
        "is_preventable": False,
        "description": "Miscellaneous return reason not captured by primary taxonomy.",
    },
]

_REASON_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    (
        "defective_product",
        ("defective", "dead on arrival", "doa", "won't turn on", "malfunction", "broken motor"),
    ),
    ("product_damaged", ("damaged", "cracked", "dented", "shattered", "scratched", "bent")),
    (
        "packaging_issue",
        ("packaging", "box crushed", "torn box", "leaked", "unsealed", "no bubble wrap"),
    ),
    ("wrong_size", ("size", "too small", "too large", "tight", "loose", "fit")),
    ("wrong_color", ("color", "colour", "shade", "hue")),
    (
        "not_as_described",
        ("not as described", "misleading", "different from photo", "fake", "false description"),
    ),
    ("incorrect_product", ("wrong item", "incorrect product", "wrong model", "sent wrong")),
    ("missing_accessories", ("missing", "no charger", "no cable", "incomplete", "absent part")),
    ("late_delivery", ("late", "delayed", "arrived after", "too slow", "missed deadline")),
    (
        "compatibility_issue",
        ("compatible", "compatibility", "doesn't fit port", "unsupported", "voltage"),
    ),
    ("poor_quality", ("cheap", "poor quality", "flimsy", "frayed", "stitching", "low quality")),
    ("duplicate_order", ("duplicate", "ordered twice", "two of the same")),
    ("changed_mind", ("changed mind", "no longer need", "don't want", "impulse")),
]


def ensure_default_return_reasons(db: Session) -> dict[str, ReturnReason]:
    """Idempotently seed all 14 canonical return reason categories."""
    existing = {r.code: r for r in db.scalars(select(ReturnReason)).all()}
    created_any = False
    for entry in DEFAULT_RETURN_REASONS:
        code = str(entry["code"])
        if code not in existing:
            reason = ReturnReason(**entry)
            db.add(reason)
            existing[code] = reason
            created_any = True
    if created_any:
        db.commit()
        for r in existing.values():
            db.refresh(r)
    return existing


def list_return_reasons(db: Session) -> list[ReturnReasonOut]:
    ensure_default_return_reasons(db)
    rows = db.scalars(select(ReturnReason).order_by(ReturnReason.name.asc())).all()
    return [ReturnReasonOut.model_validate(r) for r in rows]


def create_return_reason(db: Session, payload: ReturnReasonCreate) -> ReturnReasonOut:
    if db.scalar(select(ReturnReason).where(ReturnReason.code == payload.code)):
        raise DomainConflictError(f"Return reason code '{payload.code}' already exists")
    reason = ReturnReason(**payload.model_dump())
    db.add(reason)
    db.commit()
    db.refresh(reason)
    return ReturnReasonOut.model_validate(reason)


def classify_reason_text(text: str) -> ReasonClassifyResponse:
    """Classify free-text customer explanation into the 14 standard reason categories."""
    lowered = text.lower()
    best_code = "other"
    best_hits: list[str] = []

    for code, keywords in _REASON_KEYWORDS:
        hits = [kw for kw in keywords if kw in lowered]
        if len(hits) > len(best_hits):
            best_hits = hits
            best_code = code

    meta = next(item for item in DEFAULT_RETURN_REASONS if item["code"] == best_code)
    confidence = min(0.96, 0.58 + 0.14 * len(best_hits)) if best_hits else 0.45
    return ReasonClassifyResponse(
        reason_code=best_code,
        reason_name=str(meta["name"]),
        category_group=str(meta["category_group"]),
        confidence=round(confidence, 2),
        matched_keywords=best_hits,
    )
