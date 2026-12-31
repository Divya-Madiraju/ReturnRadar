"""Feedback, NLP sentiment, ML predictions, forecasts, anomalies, and workflow ORM models."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin, UUIDMixin

JSONType = JSON().with_variant(JSONB(), "postgresql")


class CustomerFeedback(UUIDMixin, TimestampMixin, Base):
    """Customer feedback linked to a return request and product."""

    __tablename__ = "customer_feedback"
    __table_args__ = (
        Index("ix_feedback_sentiment_cat", "sentiment_label", "complaint_category"),
    )

    return_request_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("return_requests.id", ondelete="SET NULL"), index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    feedback_text: Mapped[str] = mapped_column(Text, nullable=False)
    sentiment_label: Mapped[str] = mapped_column(String(24), default="neutral", nullable=False)
    sentiment_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 4), default=Decimal("0.0000"), nullable=False
    )
    complaint_category: Mapped[str] = mapped_column(String(64), default="general", nullable=False)
    channel: Mapped[str] = mapped_column(String(32), default="return_portal", nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class ProductReview(UUIDMixin, TimestampMixin, Base):
    """Product review record feeding ratings and dissatisfaction trend analysis."""

    __tablename__ = "product_reviews"
    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5", name="valid_review_rating"),)

    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False
    )
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str | None] = mapped_column(String(160))
    review_text: Mapped[str] = mapped_column(Text, nullable=False)
    sentiment_label: Mapped[str] = mapped_column(String(24), default="neutral", nullable=False)
    sentiment_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 4), default=Decimal("0.0000"), nullable=False
    )
    verified_purchase: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class MLPrediction(UUIDMixin, TimestampMixin, Base):
    """Stored return probability prediction with top contributing factors."""

    __tablename__ = "ml_predictions"
    __table_args__ = (
        Index("ix_ml_predictions_entity", "entity_type", "entity_id", "predicted_at"),
    )

    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    model_version: Mapped[str] = mapped_column(String(32), default="v1", nullable=False)
    predicted_probability: Mapped[Decimal] = mapped_column(Numeric(6, 5), nullable=False)
    risk_category: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    confidence_low: Mapped[Decimal | None] = mapped_column(Numeric(6, 5))
    confidence_high: Mapped[Decimal | None] = mapped_column(Numeric(6, 5))
    contributing_factors: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONType)
    predicted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ForecastingResult(UUIDMixin, TimestampMixin, Base):
    """Time-series return volume forecast and actual-vs-predicted comparison."""

    __tablename__ = "forecasting_results"
    __table_args__ = (
        Index("ix_forecast_scope_date", "granularity", "scope_type", "scope_id", "forecast_date"),
    )

    granularity: Mapped[str] = mapped_column(String(16), nullable=False)
    scope_type: Mapped[str] = mapped_column(String(32), default="global", nullable=False)
    scope_id: Mapped[str] = mapped_column(String(64), default="all", nullable=False)
    forecast_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    predicted_returns: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    lower_bound: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    upper_bound: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    actual_returns: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    mape_score: Mapped[Decimal | None] = mapped_column(Numeric(8, 4))


class AnomalyRecord(UUIDMixin, TimestampMixin, Base):
    """Statistical and unsupervised ML anomaly alert record."""

    __tablename__ = "anomaly_records"
    __table_args__ = (Index("ix_anomaly_status_sev", "status", "severity"),)

    anomaly_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(48), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False)
    anomaly_score: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    expected_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    observed_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    acknowledged_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )


class RiskAssessment(UUIDMixin, TimestampMixin, Base):
    """Explainable fraud/abuse risk indicator & authorized investigation record."""

    __tablename__ = "risk_assessments"
    __table_args__ = (
        Index("ix_risk_assessments_tier_status", "risk_tier", "investigation_status"),
    )

    subject_type: Mapped[str] = mapped_column(String(32), nullable=False)
    subject_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    risk_score: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False)
    risk_tier: Mapped[str] = mapped_column(String(24), nullable=False)
    signals: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    investigation_status: Mapped[str] = mapped_column(
        String(32), default="pending_review", nullable=False
    )
    assigned_investigator_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    resolution_notes: Mapped[str | None] = mapped_column(Text)


class Recommendation(UUIDMixin, TimestampMixin, Base):
    """Evidence-backed business recommendation to reduce avoidable returns."""

    __tablename__ = "recommendations"
    __table_args__ = (Index("ix_recommendations_priority_status", "priority", "status"),)

    problem_title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    target_entity_type: Mapped[str] = mapped_column(String(48), nullable=False)
    target_entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    potential_impact: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(24), default="medium", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)
    assigned_to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )


class Notification(UUIDMixin, TimestampMixin, Base):
    """Automated operational/executive notification record."""

    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_read", "recipient_user_id", "is_read"),
        Index("ix_notifications_alert_type_read", "alert_type", "is_read"),
        Index("ix_notifications_severity_created", "severity", "created_at"),
    )

    recipient_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    alert_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(24), default="info", nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    entity_type: Mapped[str | None] = mapped_column(String(48))
    entity_id: Mapped[str | None] = mapped_column(String(64))
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class WorkflowExecution(UUIDMixin, TimestampMixin, Base):
    """Scheduled automation and analytics job execution log."""

    __tablename__ = "workflow_executions"

    workflow_name: Mapped[str] = mapped_column(String(96), nullable=False, index=True)
    trigger_type: Mapped[str] = mapped_column(String(32), default="scheduled", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="completed", nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    items_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
