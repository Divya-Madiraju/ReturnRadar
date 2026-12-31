"""Scheduled background analytics, alert evaluation, and automation cycle runner."""

import asyncio
import contextlib
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.logging import get_logger
from app.core.redis_client import invalidate_analytics_cache
from app.models.intelligence import WorkflowExecution
from app.services.notification_service import run_automation_workflow

logger = get_logger("returnradar.scheduler")

SCHEDULED_WORKFLOWS: tuple[str, ...] = (
    "alert_rules_evaluation",
    "automated_return_summary",
    "risk_investigation_assignment",
    "supplier_quality_digest",
)


def run_scheduled_cycle(
    db: Session,
    *,
    trigger_type: str = "scheduled",
    workflows: tuple[str, ...] = SCHEDULED_WORKFLOWS,
) -> dict[str, Any]:
    """Execute the configured automation workflow sequence and log per-step outcomes."""
    started = datetime.now(UTC)
    results: list[dict[str, Any]] = []
    failed_count = 0
    total_items_processed = 0

    for wf_name in workflows:
        step_start = datetime.now(UTC)
        try:
            outcome = run_automation_workflow(
                db, workflow_name=wf_name, trigger_type=trigger_type
            )
            total_items_processed += int(outcome.get("items_processed", 0))
            results.append(outcome)
        except Exception as exc:  # pragma: no cover - defensive persistence guard
            db.rollback()
            failed_count += 1
            logger.exception("Scheduled workflow '%s' failed: %s", wf_name, exc)
            failed_row = WorkflowExecution(
                workflow_name=wf_name,
                trigger_type=trigger_type,
                status="failed",
                started_at=step_start,
                completed_at=datetime.now(UTC),
                items_processed=0,
                summary={"error": str(exc)},
            )
            db.add(failed_row)
            db.commit()
            results.append(
                {
                    "workflow_id": str(failed_row.id),
                    "workflow_name": wf_name,
                    "status": "failed",
                    "items_processed": 0,
                    "error": str(exc),
                }
            )

    invalidate_analytics_cache()
    return {
        "trigger_type": trigger_type,
        "executed_at": started.isoformat(),
        "workflows_run": len(results),
        "failed_count": failed_count,
        "total_items_processed": total_items_processed,
        "results": results,
    }


def get_schedule_status(
    db: Session,
    *,
    interval_seconds: int = 900,
    scheduler_active: bool = False,
) -> dict[str, Any]:
    """Summarize automation schedule cadence and latest execution per workflow."""
    latest: dict[str, Any] = {}
    for wf_name in SCHEDULED_WORKFLOWS:
        row = db.scalar(
            select(WorkflowExecution)
            .where(WorkflowExecution.workflow_name == wf_name)
            .order_by(desc(WorkflowExecution.started_at))
            .limit(1)
        )
        latest[wf_name] = (
            {
                "id": str(row.id),
                "status": row.status,
                "trigger_type": row.trigger_type,
                "started_at": row.started_at.isoformat(),
                "items_processed": row.items_processed,
            }
            if row is not None
            else None
        )
    return {
        "scheduler_active": scheduler_active,
        "interval_seconds": interval_seconds,
        "workflows": list(SCHEDULED_WORKFLOWS),
        "latest_executions": latest,
    }


class AutomationScheduler:
    """Async background task running scheduled ReturnRadar automation cycles."""

    def __init__(
        self,
        *,
        interval_seconds: int = 900,
        session_factory: Callable[[], Session] = SessionLocal,
    ) -> None:
        self.interval_seconds = interval_seconds
        self._session_factory = session_factory
        self._task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    def run_once(self) -> dict[str, Any]:
        """Execute a single scheduled cycle inside an isolated session."""
        db = self._session_factory()
        try:
            return run_scheduled_cycle(db, trigger_type="scheduled")
        finally:
            db.close()

    async def _loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(), timeout=float(self.interval_seconds)
                )
            except TimeoutError:
                await asyncio.to_thread(self.run_once)

    def start(self) -> None:
        if self.is_running:
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._loop(), name="returnradar-automation-scheduler")
        logger.info(
            "Background automation scheduler started (interval=%ds)", self.interval_seconds
        )

    async def stop(self) -> None:
        if not self._task:
            return
        self._stop_event.set()
        self._task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await self._task
        self._task = None
        logger.info("Background automation scheduler stopped")
