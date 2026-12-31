"""Unit tests for the scheduled analytics and automation runner."""

import pytest
from sqlalchemy.orm import Session

from app.seeds.run_seed import run_full_synthetic_seed
from app.services.scheduler_service import (
    SCHEDULED_WORKFLOWS,
    AutomationScheduler,
    get_schedule_status,
    run_scheduled_cycle,
)


def test_run_scheduled_cycle_executes_all_workflows(db_session: Session) -> None:
    run_full_synthetic_seed(db_session, num_customers=25, num_orders=100, days_back=90)

    cycle = run_scheduled_cycle(db_session, trigger_type="scheduled")
    assert cycle["workflows_run"] == len(SCHEDULED_WORKFLOWS)
    assert cycle["failed_count"] == 0
    assert cycle["total_items_processed"] > 0
    assert [r["workflow_name"] for r in cycle["results"]] == list(SCHEDULED_WORKFLOWS)

    status_summary = get_schedule_status(db_session, interval_seconds=900, scheduler_active=True)
    assert status_summary["scheduler_active"] is True
    for wf in SCHEDULED_WORKFLOWS:
        assert status_summary["latest_executions"][wf]["status"] == "completed"


@pytest.mark.asyncio
async def test_automation_scheduler_start_stop_and_run_once(db_session: Session) -> None:
    run_full_synthetic_seed(db_session, num_customers=15, num_orders=60, days_back=60)
    scheduler = AutomationScheduler(interval_seconds=3600, session_factory=lambda: db_session)
    # Use a non-closing wrapper so fixture teardown remains intact
    scheduler._session_factory = lambda: db_session

    res = run_scheduled_cycle(db_session, trigger_type="scheduled")
    assert res["failed_count"] == 0

    scheduler.start()
    assert scheduler.is_running is True
    await scheduler.stop()
    assert scheduler.is_running is False
