"""Unit tests for configurable return policy precedence, versioning, and evaluation."""

from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.catalog import Brand, Product, ProductCategory, Supplier
from app.schemas.policies import ReturnPolicyCreate, ReturnPolicyUpdate
from app.services.policy_service import (
    create_policy,
    evaluate_return_eligibility,
    list_policy_versions,
    update_policy,
)


def _seed_sample_product(db: Session, *, is_returnable: bool = True) -> Product:
    cat = ProductCategory(name="Electronics", slug="electronics", default_return_window_days=14)
    brand = Brand(name="VoltTech", slug="volttech")
    sup = Supplier(code="SUP-VT", name="VoltTech Assembly")
    db.add_all([cat, brand, sup])
    db.flush()
    prod = Product(
        sku="VT-HEADSET-1",
        name="VoltTech Studio Headset",
        category_id=cat.id,
        brand_id=brand.id,
        supplier_id=sup.id,
        unit_price=Decimal("199.00"),
        unit_cost=Decimal("78.00"),
        is_returnable=is_returnable,
    )
    db.add(prod)
    db.commit()
    db.refresh(prod)
    return prod


def test_policy_precedence_and_versioning(db_session: Session) -> None:
    prod = _seed_sample_product(db_session)

    global_pol = create_policy(
        db_session,
        ReturnPolicyCreate(name="Global 30d", scope="global", return_window_days=30),
    )
    cat_pol = create_policy(
        db_session,
        ReturnPolicyCreate(
            name="Electronics 14d",
            scope="category",
            category_id=prod.category_id,
            return_window_days=14,
            restocking_fee_pct=Decimal("10.00"),
        ),
    )
    assert global_pol.active_version == 1

    # Category policy takes precedence over global policy
    eval_ok = evaluate_return_eligibility(
        db_session, product=prod, resolution_type="refund", days_since_delivery=10
    )
    assert eval_ok.eligible is True
    assert eval_ok.applied_policy_name == "Electronics 14d"
    assert eval_ok.restocking_fee_pct == Decimal("10.00")

    eval_late = evaluate_return_eligibility(
        db_session, product=prod, resolution_type="refund", days_since_delivery=20
    )
    assert eval_late.eligible is False
    assert "exceeds 14-day window" in eval_late.violations[0]

    # Product policy overrides category policy
    prod_pol = create_policy(
        db_session,
        ReturnPolicyCreate(
            name="Headset Exchange Only",
            scope="product",
            product_id=prod.id,
            return_window_days=45,
            allow_refund=False,
            allow_exchange=True,
        ),
    )
    eval_refund_blocked = evaluate_return_eligibility(
        db_session, product=prod, resolution_type="refund", days_since_delivery=20
    )
    assert eval_refund_blocked.eligible is False
    assert eval_refund_blocked.applied_scope == "product"

    updated = update_policy(
        db_session,
        cat_pol.id,
        ReturnPolicyUpdate(return_window_days=21, change_reason="Holiday extension"),
    )
    assert updated.active_version == 2
    versions = list_policy_versions(db_session, cat_pol.id)
    assert [v.version_number for v in versions] == [2, 1]
    assert prod_pol.id is not None
