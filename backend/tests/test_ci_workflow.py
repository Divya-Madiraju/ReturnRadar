"""Validate GitHub Actions CI workflow definition."""

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_github_actions_ci_workflow_valid() -> None:
    ci_path = REPO_ROOT / ".github" / "workflows" / "ci.yml"
    assert ci_path.exists()
    workflow = yaml.safe_load(ci_path.read_text(encoding="utf-8"))

    # YAML parses unquoted 'on:' as True in PyYAML SafeLoader
    triggers = workflow.get("on") or workflow.get(True)
    assert isinstance(triggers, dict)
    assert "push" in triggers and "pull_request" in triggers

    jobs = workflow.get("jobs", {})
    assert {"backend-ci", "frontend-ci", "e2e-playwright"} <= set(jobs.keys())

    backend = jobs["backend-ci"]
    assert backend["services"]["postgres"]["image"].startswith("postgres:16")
    assert backend["services"]["redis"]["image"].startswith("redis:7")
    backend_steps = " ".join(s.get("run", "") for s in backend["steps"])
    assert "ruff check" in backend_steps
    assert "alembic upgrade head" in backend_steps
    assert "pytest" in backend_steps

    frontend = jobs["frontend-ci"]
    frontend_steps = " ".join(s.get("run", "") for s in frontend["steps"])
    assert "npm run typecheck" in frontend_steps
    assert "npm run test" in frontend_steps
    assert "npm run build" in frontend_steps
