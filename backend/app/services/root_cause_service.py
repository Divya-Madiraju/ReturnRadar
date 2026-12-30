"""Module 12: Cross-domain Root Cause Analysis engine correlating 8 failure dimensions."""

import uuid
from collections import Counter, defaultdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ml.sentiment_nlp import compute_feedback_and_review_analytics
from app.models.catalog import Product, ProductCategory, Supplier
from app.models.operations import ProductDefect
from app.models.orders import Order, OrderItem
from app.models.returns import ReturnItem, ReturnReason, ReturnRequest
from app.schemas.analytics import AnalyticsFilterParams
from app.services.analytics_filters import apply_order_filters, apply_return_filters
from app.services.supplier_analytics import compute_supplier_analytics


def compute_root_cause_analysis(
    db: Session, filters: AnalyticsFilterParams | None = None
) -> dict[str, Any]:
    """Correlate quality, description, sizing, packaging, delivery, supplier, & feedback signals."""
    f = filters or AnalyticsFilterParams()

    ord_rows = db.execute(
        apply_order_filters(
            select(
                Order.id.label("order_id"),
                Order.shipping_carrier,
                Order.delivery_duration_days,
                OrderItem.product_id,
                OrderItem.quantity,
            )
            .select_from(OrderItem)
            .join(Order, OrderItem.order_id == Order.id)
            .join(Product, OrderItem.product_id == Product.id),
            f,
        )
    ).all()

    ret_rows = db.execute(
        apply_return_filters(
            select(
                ReturnRequest.id.label("return_id"),
                ReturnRequest.order_id,
                ReturnItem.product_id,
                ReturnItem.quantity,
                ReturnItem.unit_price,
                ReturnItem.recovery_value,
                ReturnItem.processing_cost,
                ReturnReason.code.label("reason_code"),
                ReturnReason.name.label("reason_name"),
                ReturnReason.is_preventable,
                Order.shipping_carrier,
                Order.delivery_duration_days,
                Product.sku,
                Product.name.label("product_name"),
                Product.batch_code,
                Product.has_sizing_chart,
                Product.description_accuracy_score,
                ProductCategory.name.label("category_name"),
                Supplier.name.label("supplier_name"),
                Supplier.reliability_score,
            )
            .select_from(ReturnItem)
            .join(ReturnRequest, ReturnItem.return_request_id == ReturnRequest.id)
            .join(Order, ReturnRequest.order_id == Order.id)
            .join(ReturnReason, ReturnItem.reason_id == ReturnReason.id)
            .join(Product, ReturnItem.product_id == Product.id)
            .join(ProductCategory, Product.category_id == ProductCategory.id)
            .join(Supplier, Product.supplier_id == Supplier.id),
            f,
        )
    ).all()

    defects = db.scalars(select(ProductDefect)).all()
    products_by_id = {p.id: p for p in db.scalars(select(Product)).all()}
    sup_analytics = compute_supplier_analytics(db, f)
    fb_analytics = compute_feedback_and_review_analytics(db)

    total_ret_qty = sum(int(r.quantity) for r in ret_rows)
    preventable_qty = sum(int(r.quantity) for r in ret_rows if r.is_preventable)

    # Sold units by sizing chart flag & carrier
    sold_no_chart = 0
    sold_with_chart = 0
    carrier_sold: Counter[str] = Counter()
    carrier_slow: Counter[str] = Counter()
    seen_orders: set[uuid.UUID] = set()
    for o in ord_rows:
        p = products_by_id.get(o.product_id)
        if p and not p.has_sizing_chart:
            sold_no_chart += int(o.quantity)
        else:
            sold_with_chart += int(o.quantity)
        carrier_sold[o.shipping_carrier] += int(o.quantity)
        if o.order_id not in seen_orders:
            seen_orders.add(o.order_id)
            if (o.delivery_duration_days or 0) >= 6:
                carrier_slow[o.shipping_carrier] += 1

    # Helper accumulator per dimension
    dims: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"qty": 0, "net_cost": 0.0, "skus": Counter(), "categories": Counter()}
    )
    sku_causes: dict[uuid.UUID, dict[str, Any]] = {}
    cat_causes: dict[str, Counter[str]] = defaultdict(Counter)

    for r in ret_rows:
        qty = int(r.quantity)
        net_loss = max(
            0.0,
            float(r.unit_price) * qty + float(r.processing_cost) - float(r.recovery_value),
        )
        rc = r.reason_code

        if rc in {"defective_product", "poor_quality"}:
            dkey = "product_quality"
        elif rc in {"wrong_size", "wrong_color"} or (
            not r.has_sizing_chart and rc == "changed_mind"
        ):
            dkey = "sizing_and_fit"
        elif (
            rc in {"not_as_described", "compatibility_issue"}
            or float(r.description_accuracy_score) < 0.80
        ):
            dkey = "description_accuracy"
        elif rc in {"product_damaged", "packaging_issue"}:
            dkey = "packaging_quality"
        elif rc == "late_delivery" or (r.delivery_duration_days or 0) >= 6:
            dkey = "delivery_performance"
        else:
            dkey = "customer_preference_or_other"

        dims[dkey]["qty"] += qty
        dims[dkey]["net_cost"] += net_loss
        dims[dkey]["skus"][f"{r.sku} ({r.product_name})"] += qty
        dims[dkey]["categories"][r.category_name] += qty
        cat_causes[r.category_name][dkey] += qty

        sk = sku_causes.setdefault(
            r.product_id,
            {
                "product_id": str(r.product_id),
                "sku": r.sku,
                "product_name": r.product_name,
                "category": r.category_name,
                "supplier": r.supplier_name,
                "batch_code": r.batch_code,
                "returned_units": 0,
                "net_impact": 0.0,
                "dimensions": Counter(),
                "has_sizing_chart": bool(r.has_sizing_chart),
                "description_accuracy_score": float(r.description_accuracy_score),
            },
        )
        sk["returned_units"] += qty
        sk["net_impact"] += net_loss
        sk["dimensions"][dkey] += qty

    def _share(q: int) -> float:
        return round((q / total_ret_qty * 100.0) if total_ret_qty > 0 else 0.0, 1)

    def _sev(share_pct: float) -> str:
        if share_pct >= 22.0:
            return "critical"
        if share_pct >= 12.0:
            return "high"
        return "medium"

    # Assemble structured 8 dimensions
    dimensions_out: list[dict[str, Any]] = []

    # 1. Product quality
    pq = dims["product_quality"]
    pq_share = _share(pq["qty"])
    dimensions_out.append(
        {
            "dimension": "product_quality",
            "label": "Product Quality & Manufacturing Defects",
            "severity": _sev(pq_share),
            "affected_returns": pq["qty"],
            "share_of_returns_pct": pq_share,
            "financial_impact": round(pq["net_cost"], 2),
            "evidence": {
                "qc_defects_logged": len(defects),
                "top_skus": [{"label": k, "units": v} for k, v in pq["skus"].most_common(4)],
            },
            "explanation": (
                f"{pq['qty']} returned units ({pq_share}%) stem from hardware defects or "
                f"poor quality, supported by {len(defects)} QC defect inspection logs."
            ),
            "recommended_action": (
                "Isolate affected SKU batches for pre-shipment functional burn-in testing "
                "and vendor CAPA review."
            ),
        }
    )

    # 2. Sizing & fit
    sf = dims["sizing_and_fit"]
    sf_share = _share(sf["qty"])
    ret_no_chart = sum(
        int(r.quantity) for r in ret_rows if not r.has_sizing_chart
    )
    ret_with_chart = max(0, total_ret_qty - ret_no_chart)
    rate_no_chart = round((ret_no_chart / max(1, sold_no_chart)) * 100.0, 1)
    rate_with_chart = round((ret_with_chart / max(1, sold_with_chart)) * 100.0, 1)
    dimensions_out.append(
        {
            "dimension": "sizing_and_fit",
            "label": "Sizing Charts & Fit Clarity",
            "severity": _sev(sf_share),
            "affected_returns": sf["qty"],
            "share_of_returns_pct": sf_share,
            "financial_impact": round(sf["net_cost"], 2),
            "evidence": {
                "return_rate_without_sizing_chart_pct": rate_no_chart,
                "return_rate_with_sizing_chart_pct": rate_with_chart,
                "top_skus": [{"label": k, "units": v} for k, v in sf["skus"].most_common(4)],
            },
            "explanation": (
                f"Products without sizing charts exhibit a {rate_no_chart}% return rate vs "
                f"{rate_with_chart}% for documented SKUs, driving {sf['qty']} fit/sizing returns."
            ),
            "recommended_action": (
                "Publish garment measurement tables and fit callouts on apparel/footwear PDPs."
            ),
        }
    )

    # 3. Description accuracy
    da = dims["description_accuracy"]
    da_share = _share(da["qty"])
    low_acc_skus = [
        p.sku for p in products_by_id.values() if float(p.description_accuracy_score) < 0.85
    ]
    dimensions_out.append(
        {
            "dimension": "description_accuracy",
            "label": "Listing Descriptions & Compatibility Accuracy",
            "severity": _sev(da_share),
            "affected_returns": da["qty"],
            "share_of_returns_pct": da_share,
            "financial_impact": round(da["net_cost"], 2),
            "evidence": {
                "low_accuracy_sku_count": len(low_acc_skus),
                "top_skus": [{"label": k, "units": v} for k, v in da["skus"].most_common(4)],
            },
            "explanation": (
                f"{len(low_acc_skus)} catalog SKUs score below 0.85 description accuracy, "
                f"contributing to {da['qty']} expectation-mismatch and compatibility returns."
            ),
            "recommended_action": (
                "Audit PDP technical specs, connector compatibility matrices, and imagery."
            ),
        }
    )

    # 4. Packaging quality
    pk = dims["packaging_quality"]
    pk_share = _share(pk["qty"])
    dimensions_out.append(
        {
            "dimension": "packaging_quality",
            "label": "Transit Packaging & Protective Cushioning",
            "severity": _sev(pk_share),
            "affected_returns": pk["qty"],
            "share_of_returns_pct": pk_share,
            "financial_impact": round(pk["net_cost"], 2),
            "evidence": {
                "top_categories": [
                    {"label": k, "units": v} for k, v in pk["categories"].most_common(3)
                ],
                "top_skus": [{"label": k, "units": v} for k, v in pk["skus"].most_common(4)],
            },
            "explanation": (
                f"{pk['qty']} returns ({pk_share}%) cite transit damage or crushed outer cartons."
            ),
            "recommended_action": (
                "Upgrade protective corner inserts, double-wall boxes, and fragile labels."
            ),
        }
    )

    # 5. Delivery performance
    dp = dims["delivery_performance"]
    dp_share = _share(dp["qty"])
    slow_carriers = sorted(carrier_slow.items(), key=lambda kv: kv[1], reverse=True)
    dimensions_out.append(
        {
            "dimension": "delivery_performance",
            "label": "Carrier Transit Delays & Delivery SLA",
            "severity": _sev(dp_share),
            "affected_returns": dp["qty"],
            "share_of_returns_pct": dp_share,
            "financial_impact": round(dp["net_cost"], 2),
            "evidence": {
                "slow_deliveries_6plus_days_by_carrier": [
                    {"carrier": c, "slow_orders": cnt} for c, cnt in slow_carriers
                ],
                "top_skus": [{"label": k, "units": v} for k, v in dp["skus"].most_common(3)],
            },
            "explanation": (
                f"{dp['qty']} returns ({dp_share}%) involve late arrivals or "
                "transit durations >= 6 days."
            ),
            "recommended_action": (
                "Rebalance lane volume away from slow carriers and tighten delivery ETAs."
            ),
        }
    )

    # 6. Supplier performance
    weak_sups = [
        s
        for s in sup_analytics["suppliers"]
        if s["return_rate_pct"] >= 15.0 or s["defect_count"] >= 3
    ]
    sup_qty = sum(s["returned_units"] for s in weak_sups)
    sup_share = _share(sup_qty)
    dimensions_out.append(
        {
            "dimension": "supplier_performance",
            "label": "Supplier Reliability & Defect Concentration",
            "severity": _sev(sup_share),
            "affected_returns": sup_qty,
            "share_of_returns_pct": sup_share,
            "financial_impact": round(sum(s["returned_value"] for s in weak_sups), 2),
            "evidence": {
                "flagged_suppliers": [
                    {
                        "name": s["name"],
                        "return_rate_pct": s["return_rate_pct"],
                        "defect_count": s["defect_count"],
                        "score": s["performance_score"],
                    }
                    for s in weak_sups[:5]
                ],
                "batch_analysis": sup_analytics["batch_analysis"][:4],
            },
            "explanation": (
                f"{len(weak_sups)} supplier(s) exceed 15% return rate or >= 3 confirmed defects, "
                f"accounting for {sup_qty} returned units."
            ),
            "recommended_action": (
                "Conduct supplier QA audits and require lot-level inspection certificates "
                "before inbound putaway."
            ),
        }
    )

    # 7. Category concentration
    top_cats = sorted(
        (
            {
                "category": cat,
                "dominant_dimension": cnts.most_common(1)[0][0],
                "total_returned": sum(cnts.values()),
                "breakdown": dict(cnts),
            }
            for cat, cnts in cat_causes.items()
        ),
        key=lambda x: x["total_returned"],
        reverse=True,
    )
    top_cat_qty = top_cats[0]["total_returned"] if top_cats else 0
    dimensions_out.append(
        {
            "dimension": "category_concentration",
            "label": "Category-Specific Structural Drivers",
            "severity": _sev(_share(top_cat_qty)),
            "affected_returns": top_cat_qty,
            "share_of_returns_pct": _share(top_cat_qty),
            "financial_impact": round(sum(d["net_cost"] for d in dims.values()), 2),
            "evidence": {"categories": top_cats[:5]},
            "explanation": (
                f"Highest-volume return category is '{top_cats[0]['category']}' "
                f"({top_cat_qty} units, led by {top_cats[0]['dominant_dimension']})."
                if top_cats
                else "No category data available."
            ),
            "recommended_action": (
                "Prioritize category onboarding checklists matching each category's top driver."
            ),
        }
    )

    # 8. Customer feedback sentiment drivers
    fb_sum = fb_analytics["summary"]
    neg_cnt = fb_sum["negative_count"]
    dimensions_out.append(
        {
            "dimension": "customer_feedback_sentiment",
            "label": "Customer Sentiment & Text Complaint Signals",
            "severity": "high" if fb_sum["negative_feedback_pct"] >= 35.0 else "medium",
            "affected_returns": neg_cnt,
            "share_of_returns_pct": fb_sum["negative_feedback_pct"],
            "financial_impact": 0.0,
            "evidence": {
                "negative_feedback_pct": fb_sum["negative_feedback_pct"],
                "avg_review_rating": fb_sum["avg_review_rating"],
                "top_complaint_themes": fb_analytics["complaint_breakdown"][:5],
            },
            "explanation": (
                f"{neg_cnt} negative customer feedback entries ({fb_sum['negative_feedback_pct']}%"
                ") highlight recurring post-delivery dissatisfaction themes."
            ),
            "recommended_action": (
                "Pair NLP complaint keywords directly with PDP copy updates and packaging triage."
            ),
        }
    )

    dimensions_out.sort(key=lambda d: d["affected_returns"], reverse=True)

    product_rc_list: list[dict[str, Any]] = []
    for sk in sku_causes.values():
        ranked = sk["dimensions"].most_common()
        product_rc_list.append(
            {
                "product_id": sk["product_id"],
                "sku": sk["sku"],
                "product_name": sk["product_name"],
                "category": sk["category"],
                "supplier": sk["supplier"],
                "batch_code": sk["batch_code"],
                "returned_units": sk["returned_units"],
                "net_impact": round(sk["net_impact"], 2),
                "primary_root_cause": ranked[0][0] if ranked else "unknown",
                "secondary_root_cause": ranked[1][0] if len(ranked) > 1 else None,
                "has_sizing_chart": sk["has_sizing_chart"],
                "description_accuracy_score": sk["description_accuracy_score"],
            }
        )
    product_rc_list.sort(key=lambda x: x["returned_units"], reverse=True)

    return {
        "summary": {
            "total_returned_units_analyzed": total_ret_qty,
            "preventable_returned_units": preventable_qty,
            "preventable_share_pct": _share(preventable_qty),
            "top_systemic_driver": dimensions_out[0]["label"] if dimensions_out else "N/A",
            "dimensions_evaluated": len(dimensions_out),
        },
        "root_cause_dimensions": dimensions_out,
        "category_root_causes": top_cats,
        "product_root_causes": product_rc_list[:20],
    }
