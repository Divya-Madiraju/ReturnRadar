"""Module 8: Explainable return probability inference, confidence intervals, and persistence."""

import json
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import DomainNotFoundError
from app.ml.feature_engineering import build_live_inference_features
from app.ml.return_predictor import (
    BENCHMARK_META_FILENAME,
    MODEL_ARTIFACT_FILENAME,
    train_and_benchmark_return_models,
)
from app.models.catalog import Product
from app.models.intelligence import MLPrediction
from app.models.orders import Order


def _classify_risk(prob: float) -> str:
    if prob >= 0.35:
        return "high"
    if prob >= 0.18:
        return "medium"
    return "low"


def load_or_train_bundle(
    db: Session, *, artifacts_dir: Path | None = None
) -> dict[str, Any]:
    """Load persisted ML model bundle or train from DB history if missing."""
    target_dir = artifacts_dir or get_settings().artifacts_dir
    bundle_path = target_dir / MODEL_ARTIFACT_FILENAME
    if not bundle_path.exists():
        train_and_benchmark_return_models(db, artifacts_dir=target_dir)
    return dict(joblib.load(bundle_path))


def get_model_benchmark(
    db: Session, *, artifacts_dir: Path | None = None
) -> dict[str, Any]:
    """Return latest model benchmark comparison and feature importance."""
    target_dir = artifacts_dir or get_settings().artifacts_dir
    meta_path = target_dir / BENCHMARK_META_FILENAME
    if not meta_path.exists():
        return train_and_benchmark_return_models(db, artifacts_dir=target_dir)
    return dict(json.loads(meta_path.read_text(encoding="utf-8")))


def _explain_instance_drivers(
    bundle: dict[str, Any], row: dict[str, Any], base_prob: float
) -> list[dict[str, Any]]:
    """Compute local perturbation impacts and human-readable explanations."""
    pipe = bundle["pipeline"]
    feature_cols: list[str] = bundle["feature_cols"]
    medians: dict[str, float] = bundle["feature_medians"]

    label_map = {
        "product_prior_return_rate": "Historical SKU return rate",
        "customer_prior_return_rate": "Customer historical return rate",
        "has_sizing_chart": "Sizing chart availability",
        "description_accuracy_score": "Product description accuracy",
        "delivery_duration_days": "Delivery duration (days)",
        "product_prior_defect_rate": "Historical product defect rate",
        "supplier_reliability_score": "Supplier reliability score",
        "product_rating": "Customer product rating",
        "unit_price": "Unit price",
    }

    drivers: list[dict[str, Any]] = []
    for feat, median_val in medians.items():
        if feat not in label_map:
            continue
        perturbed = dict(row)
        perturbed[feat] = median_val
        p_df = pd.DataFrame([perturbed])[feature_cols]
        alt_prob = float(pipe.predict_proba(p_df)[0, 1])
        impact = round(base_prob - alt_prob, 4)
        if abs(impact) < 0.002 and feat not in {
            "product_prior_return_rate",
            "has_sizing_chart",
            "delivery_duration_days",
        }:
            continue
        drivers.append(
            {
                "feature": feat,
                "label": label_map[feat],
                "observed_value": round(float(row[feat]), 4),
                "probability_impact": impact,
                "direction": "increases_risk" if impact >= 0 else "reduces_risk",
            }
        )

    drivers.sort(key=lambda d: abs(d["probability_impact"]), reverse=True)
    return drivers[:6]


def predict_return_risk(
    db: Session,
    *,
    product_id: uuid.UUID,
    customer_id: uuid.UUID | None = None,
    order_quantity: int = 1,
    delivery_duration_days: int = 3,
    discount_ratio: float = 0.0,
    shipping_cost: float = 7.5,
    sales_channel: str = "web_store",
    shipping_carrier: str = "FastShip",
    payment_method: str = "card",
    entity_type: str = "simulation",
    entity_id: str | None = None,
    persist: bool = True,
    artifacts_dir: Path | None = None,
) -> dict[str, Any]:
    """Predict return probability, risk tier, confidence interval, and drivers."""
    if db.get(Product, product_id) is None:
        raise DomainNotFoundError("Product not found")

    bundle = load_or_train_bundle(db, artifacts_dir=artifacts_dir)
    pipe = bundle["pipeline"]
    meta = bundle["metadata"]
    feature_cols: list[str] = bundle["feature_cols"]

    feat_row = build_live_inference_features(
        db,
        product_id=product_id,
        customer_id=customer_id,
        order_quantity=order_quantity,
        delivery_duration_days=delivery_duration_days,
        discount_ratio=discount_ratio,
        shipping_cost=shipping_cost,
        sales_channel=sales_channel,
        shipping_carrier=shipping_carrier,
        payment_method=payment_method,
    )
    frame = pd.DataFrame([feat_row])[feature_cols]
    prob = float(pipe.predict_proba(frame)[0, 1])
    hw = float(meta.get("uncertainty_halfwidth", 0.08))
    conf_low = round(max(0.0, prob - hw), 4)
    conf_high = round(min(1.0, prob + hw), 4)
    risk_tier = _classify_risk(prob)
    drivers = _explain_instance_drivers(bundle, feat_row, prob)
    now = datetime.now(UTC)

    target_id = entity_id or str(product_id)
    if persist:
        db.add(
            MLPrediction(
                entity_type=entity_type,
                entity_id=target_id,
                model_name=meta["selected_model"],
                model_version=meta["model_version"],
                predicted_probability=Decimal(f"{prob:.5f}"),
                risk_category=risk_tier,
                confidence_low=Decimal(f"{conf_low:.5f}"),
                confidence_high=Decimal(f"{conf_high:.5f}"),
                contributing_factors=drivers,
                predicted_at=now,
            )
        )
        db.commit()

    return {
        "entity_type": entity_type,
        "entity_id": target_id,
        "product_id": str(product_id),
        "model_name": meta["selected_model"],
        "model_version": meta["model_version"],
        "predicted_probability": round(prob, 4),
        "risk_category": risk_tier,
        "confidence_interval": [conf_low, conf_high],
        "contributing_factors": drivers,
        "predicted_at": now.isoformat(),
    }


def score_catalog_and_recent_orders(
    db: Session, *, limit_orders: int = 25, artifacts_dir: Path | None = None
) -> dict[str, Any]:
    """Score all active products and recent orders and store predictions."""
    products = db.scalars(select(Product).order_by(Product.sku)).all()
    bundle = load_or_train_bundle(db, artifacts_dir=artifacts_dir)
    meta = bundle["metadata"]

    sku_predictions: list[dict[str, Any]] = []
    for prod in products:
        res = predict_return_risk(
            db,
            product_id=prod.id,
            entity_type="product",
            entity_id=str(prod.id),
            persist=True,
            artifacts_dir=artifacts_dir,
        )
        res["sku"] = prod.sku
        res["product_name"] = prod.name
        sku_predictions.append(res)

    sku_predictions.sort(key=lambda x: x["predicted_probability"], reverse=True)

    recent_orders = db.scalars(
        select(Order).order_by(desc(Order.order_date)).limit(limit_orders)
    ).all()
    order_predictions: list[dict[str, Any]] = []
    for order in recent_orders:
        if not order.items:
            continue
        first = order.items[0]
        res = predict_return_risk(
            db,
            product_id=first.product_id,
            customer_id=order.customer_id,
            order_quantity=first.quantity,
            delivery_duration_days=order.delivery_duration_days or 3,
            shipping_cost=float(order.shipping_cost),
            sales_channel=order.sales_channel,
            shipping_carrier=order.shipping_carrier,
            payment_method=order.payment_method,
            entity_type="order",
            entity_id=str(order.id),
            persist=True,
            artifacts_dir=artifacts_dir,
        )
        res["order_number"] = order.order_number
        order_predictions.append(res)

    order_predictions.sort(key=lambda x: x["predicted_probability"], reverse=True)
    return {
        "model_metadata": meta,
        "product_risk_rankings": sku_predictions,
        "order_risk_rankings": order_predictions,
    }
