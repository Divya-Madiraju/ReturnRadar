"""SQLAlchemy ORM models package."""

from app.core.database import Base
from app.models.auth import AuditLog, Permission, Role, RolePermission, User
from app.models.catalog import Brand, Inventory, Product, ProductCategory, Supplier, Warehouse
from app.models.intelligence import (
    AnomalyRecord,
    CustomerFeedback,
    ForecastingResult,
    MLPrediction,
    Notification,
    ProductReview,
    Recommendation,
    RiskAssessment,
    WorkflowExecution,
)
from app.models.operations import (
    PolicyVersion,
    PolicyViolation,
    ProductDefect,
    ProductInspection,
    ReturnPolicy,
    ReturnShipment,
)
from app.models.orders import Customer, Order, OrderItem
from app.models.returns import (
    Exchange,
    Refund,
    Replacement,
    ReturnItem,
    ReturnReason,
    ReturnRequest,
)

__all__ = [
    "AnomalyRecord",
    "AuditLog",
    "Base",
    "Brand",
    "Customer",
    "CustomerFeedback",
    "Exchange",
    "ForecastingResult",
    "Inventory",
    "MLPrediction",
    "Notification",
    "Order",
    "OrderItem",
    "Permission",
    "PolicyVersion",
    "PolicyViolation",
    "Product",
    "ProductCategory",
    "ProductDefect",
    "ProductInspection",
    "ProductReview",
    "Recommendation",
    "Refund",
    "Replacement",
    "ReturnItem",
    "ReturnPolicy",
    "ReturnReason",
    "ReturnRequest",
    "ReturnShipment",
    "RiskAssessment",
    "Role",
    "RolePermission",
    "Supplier",
    "User",
    "Warehouse",
    "WorkflowExecution",
]
