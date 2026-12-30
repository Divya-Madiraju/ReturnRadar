"""Executive reporting preview and CSV/Excel/PDF download endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac import require_permissions
from app.models.auth import User
from app.schemas.analytics import AnalyticsFilterParams, get_analytics_filters
from app.services.auth_service import record_audit_event
from app.services.reporting_service import (
    ExportFormat,
    ReportType,
    build_report_payload,
    render_csv_report,
    render_pdf_report,
    render_xlsx_report,
)

router = APIRouter(prefix="/reports", tags=["reports"])

MEDIA_TYPES: dict[str, str] = {
    "csv": "text/csv; charset=utf-8",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}


@router.get("/preview")
def preview_report(
    report_type: ReportType = Query(default="executive_summary"),
    filters: AnalyticsFilterParams = Depends(get_analytics_filters),
    actor: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return build_report_payload(db, report_type=report_type, filters=filters, viewer=actor)


@router.get("/export")
def export_report(
    report_type: ReportType = Query(default="executive_summary"),
    export_format: ExportFormat = Query(default="csv", alias="format"),
    filters: AnalyticsFilterParams = Depends(get_analytics_filters),
    actor: User = Depends(require_permissions("reports:export")),
    db: Session = Depends(get_db),
) -> Response:
    payload = build_report_payload(db, report_type=report_type, filters=filters, viewer=actor)

    if export_format == "csv":
        content = render_csv_report(payload)
    elif export_format == "xlsx":
        content = render_xlsx_report(payload)
    else:
        content = render_pdf_report(payload)

    filename = f"returnradar_{report_type}.{export_format}"
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="report.exported",
        entity_type="report",
        entity_id=report_type,
        details={"format": export_format, "bytes": len(content)},
    )
    db.commit()

    return Response(
        content=content,
        media_type=MEDIA_TYPES[export_format],
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
