"""Tests verifying leak-free ML feature engineering and live feature extraction."""

import uuid

from sqlalchemy.orm import Session

from app.ml.feature_engineering import (
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    build_live_inference_features,
    build_order_item_feature_frame,
)
from app.seeds.run_seed import run_full_synthetic_seed


def test_feature_frame_is_leak_free_and_complete(db_session: Session) -> None:
    run_full_synthetic_seed(db_session, num_customers=40, num_orders=160, days_back=120)
    df = build_order_item_feature_frame(db_session)

    assert len(df) >= 160
    expected_cols = set(NUMERIC_FEATURES) | set(CATEGORICAL_FEATURES) | {"is_returned"}
    assert expected_cols <= set(df.columns)
    assert df[NUMERIC_FEATURES].isna().sum().sum() == 0
    assert df["is_returned"].isin([0, 1]).all()

    # Chronological leak-free check: very first row ever has 0 prior orders for both customer & SKU
    first = df.iloc[0]
    assert first["customer_prior_orders"] == 0.0
    assert first["product_prior_orders"] == 0.0

    # Live feature extraction matches feature schema
    pid = uuid.UUID(df.iloc[-1]["product_id"])
    live_row = build_live_inference_features(db_session, product_id=pid, order_quantity=2)
    for col in NUMERIC_FEATURES + CATEGORICAL_FEATURES:
        assert col in live_row
