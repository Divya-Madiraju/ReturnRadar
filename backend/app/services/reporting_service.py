"""Reporting engine generating executive CSV, Excel (XLSX), and PDF reports from live data."""

import csv
import io
from datetime import UTC, datetime
from typing import Any, Literal

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.ml.anomaly_detector import list_anomalies
from app.models.auth import User
from app.schemas.analytics import AnalyticsFilterParams
from app.services.dashboard_service import compute_overview_dashboard
from app.services.financial_analytics import compute_financial_analytics
from app.services.ml_prediction_service import (
    get_model_benchmark,
    score_catalog_and_recent_orders,
)
from app.services.recommendation_service import list_recommendations
from app.services.supplier_analytics import compute_supplier_analytics

ReportType = Literal[
    "executive_summary",
    "financial_impact",
    "supplier_quality",
    "ml_risk_intelligence",
]
ExportFormat = Literal["csv", "xlsx", "pdf"]


def build_report_payload(
    db: Session,
    *,
    report_type: ReportType,
    filters: AnalyticsFilterParams | None = None,
    viewer: User | None = None,
) -> dict[str, Any]:
    """Assemble live database metrics and tables for the selected report type."""
    f = filters or AnalyticsFilterParams()
    generated_at = datetime.now(UTC).isoformat()

    if report_type == "executive_summary":
        dash = compute_overview_dashboard(db, viewer=viewer, filters=f)
        recs = list_recommendations(db)[:10]
        return {
            "report_type": report_type,
            "title": "ReturnRadar Executive Monthly Return Intelligence Report",
            "generated_at": generated_at,
            "kpis": dash["kpis"],
            "sections": [
                {
                    "name": "Top Return Reasons",
                    "columns": [
                        "Reason",
                        "Category Group",
                        "Returned Units",
                        "Returned Value ($)",
                    ],
                    "rows": [
                        [
                            r["reason_name"],
                            r["category_group"],
                            r["count"],
                            r["returned_value"],
                        ]
                        for r in dash["charts"]["reason_distribution"][:10]
                    ],
                },
                {
                    "name": "Highest-Return Products",
                    "columns": ["SKU", "Product", "Sold", "Returned", "Return Rate (%)"],
                    "rows": [
                        [
                            p["sku"],
                            p["name"],
                            p["sold_units"],
                            p["returned_units"],
                            p["return_rate_pct"],
                        ]
                        for p in dash["charts"]["product_comparison"]
                    ],
                },
                {
                    "name": "Priority Recommendations",
                    "columns": ["Priority", "Category", "Problem", "Status"],
                    "rows": [
                        [rc["priority"], rc["category"], rc["problem_title"], rc["status"]]
                        for rc in recs
                    ],
                },
            ],
        }

    if report_type == "financial_impact":
        fin = compute_financial_analytics(db, f)
        return {
            "report_type": report_type,
            "title": "ReturnRadar Financial & Net Economic Impact Report",
            "generated_at": generated_at,
            "kpis": fin["summary"],
            "sections": [
                {
                    "name": "Category Financial Impact",
                    "columns": [
                        "Category",
                        "Returned Value ($)",
                        "Recoverable Value ($)",
                        "Processing Cost ($)",
                        "Net Economic Impact ($)",
                    ],
                    "rows": [
                        [
                            c["category"],
                            c["returned_value"],
                            c["recoverable_value"],
                            c["processing_cost"],
                            c["net_impact"],
                        ]
                        for c in fin["category_breakdown"]
                    ],
                },
                {
                    "name": "Top Product Financial Exposure",
                    "columns": [
                        "SKU",
                        "Product",
                        "Returned Units",
                        "Returned Value ($)",
                        "Recovery ($)",
                        "Net Impact ($)",
                    ],
                    "rows": [
                        [
                            p["sku"],
                            p["product_name"],
                            p["returned_units"],
                            p["returned_value"],
                            p["recoverable_value"],
                            p["net_impact"],
                        ]
                        for p in fin["product_breakdown"][:15]
                    ],
                },
            ],
        }

    if report_type == "supplier_quality":
        sup = compute_supplier_analytics(db, f)
        return {
            "report_type": report_type,
            "title": "ReturnRadar Supplier & Batch Quality Report",
            "generated_at": generated_at,
            "kpis": {
                "total_suppliers": len(sup["suppliers"]),
                "flagged_suppliers": len(sup["flagged_suppliers"]),
                "tracked_batches": len(sup["batch_analysis"]),
            },
            "sections": [
                {
                    "name": "Supplier Performance Scorecard",
                    "columns": [
                        "Supplier",
                        "Region",
                        "Return Rate (%)",
                        "Defects Logged",
                        "Score",
                        "Tier",
                        "Top Reason",
                    ],
                    "rows": [
                        [
                            s["name"],
                            s["region"],
                            s["return_rate_pct"],
                            s["defect_count"],
                            s["performance_score"],
                            s["status_tier"],
                            s["top_return_reason"],
                        ]
                        for s in sup["suppliers"]
                    ],
                },
                {
                    "name": "High-Risk Product Batches",
                    "columns": ["Supplier", "Batch Code", "Returned Units", "Defect Count"],
                    "rows": [
                        [
                            b["supplier_name"],
                            b["batch_code"],
                            b["returned_units"],
                            b["defect_count"],
                        ]
                        for b in sup["batch_analysis"][:15]
                    ],
                },
            ],
        }

    # ml_risk_intelligence
    bench = get_model_benchmark(db)
    scored = score_catalog_and_recent_orders(db, limit_orders=12)
    anomalies = list_anomalies(db)[:15]
    return {
        "report_type": report_type,
        "title": "ReturnRadar ML Risk & Anomaly Intelligence Report",
        "generated_at": generated_at,
        "kpis": {
            "selected_model": bench["selected_model"],
            "model_version": bench["model_version"],
            "train_samples": bench["train_samples"],
            "validation_samples": bench["validation_samples"],
            "open_anomalies_listed": len(anomalies),
        },
        "sections": [
            {
                "name": "Model Benchmark Comparison",
                "columns": ["Model", "ROC-AUC", "PR-AUC", "F1", "Precision", "Recall", "Brier"],
                "rows": [
                    [
                        b["model_name"],
                        b["roc_auc"],
                        b["pr_auc"],
                        b["f1"],
                        b["precision"],
                        b["recall"],
                        b["brier_score"],
                    ]
                    for b in bench["benchmarks"]
                ],
            },
            {
                "name": "Highest Predicted Risk SKUs",
                "columns": ["SKU", "Product", "Predicted Prob", "Risk Tier"],
                "rows": [
                    [
                        p["sku"],
                        p["product_name"],
                        p["predicted_probability"],
                        p["risk_category"],
                    ]
                    for p in scored["product_risk_rankings"][:12]
                ],
            },
            {
                "name": "Detected Anomalies",
                "columns": ["Type", "Severity", "Score", "Status", "Explanation"],
                "rows": [
                    [
                        a["anomaly_type"],
                        a["severity"],
                        a["anomaly_score"],
                        a["status"],
                        a["explanation"][:110],
                    ]
                    for a in anomalies
                ],
            },
        ],
    }


def render_csv_report(payload: dict[str, Any]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([payload["title"]])
    writer.writerow(["Generated At", payload["generated_at"]])
    writer.writerow([])
    writer.writerow(["Metric", "Value"])
    for k, v in payload["kpis"].items():
        writer.writerow([k.replace("_", " ").title(), v])

    for sec in payload["sections"]:
        writer.writerow([])
        writer.writerow([sec["name"]])
        writer.writerow(sec["columns"])
        for row in sec["rows"]:
            writer.writerow(row)
    return buf.getvalue().encode("utf-8")


def render_xlsx_report(payload: dict[str, Any]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "KPI Summary"
    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    ws.append([payload["title"]])
    ws.append(["Generated At", payload["generated_at"]])
    ws.append([])
    ws.append(["Metric", "Value"])
    for cell in ws[4]:
        cell.fill = header_fill
        cell.font = header_font
    for k, v in payload["kpis"].items():
        ws.append([k.replace("_", " ").title(), v])

    for sec in payload["sections"]:
        sheet = wb.create_sheet(title=sec["name"][:31])
        sheet.append(sec["columns"])
        for cell in sheet[1]:
            cell.fill = header_fill
            cell.font = header_font
        for row in sec["rows"]:
            sheet.append(row)
        for col in sheet.columns:
            max_len = max((len(str(c.value or "")) for c in col), default=12)
            sheet.column_dimensions[col[0].column_letter].width = min(48, max(12, max_len + 3))

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def render_pdf_report(payload: dict[str, Any]) -> bytes:
    out = io.BytesIO()
    doc = SimpleDocTemplate(out, pagesize=letter, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    elements: list[Any] = [
        Paragraph(payload["title"], styles["Title"]),
        Paragraph(f"Generated: {payload['generated_at']}", styles["Normal"]),
        Spacer(1, 12),
        Paragraph("Key Summary Metrics", styles["Heading2"]),
    ]

    kpi_rows = [["Metric", "Value"]] + [
        [k.replace("_", " ").title(), str(v)] for k, v in payload["kpis"].items()
    ]
    kpi_table = Table(kpi_rows, colWidths=[260, 240])
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ]
        )
    )
    elements.extend([kpi_table, Spacer(1, 14)])

    for sec in payload["sections"]:
        elements.append(Paragraph(sec["name"], styles["Heading2"]))
        rows = [sec["columns"]] + [
            [str(cell)[:45] for cell in row] for row in sec["rows"][:25]
        ]
        if len(rows) == 1:
            rows.append(["No records for selected filters"] + [""] * (len(sec["columns"]) - 1))
        tbl = Table(rows, repeatRows=1)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ]
            )
        )
        elements.extend([tbl, Spacer(1, 12)])

    doc.build(elements)
    return out.getvalue()
