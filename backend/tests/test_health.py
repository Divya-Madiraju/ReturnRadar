"""Unit tests for application factory, configuration, and health endpoint."""

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_health_endpoints_return_ok() -> None:
    app = create_app(Settings(environment="test"))
    client = TestClient(app)

    for path in ("/health", "/api/v1/health"):
        resp = client.get(path)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"
        assert data["service"] == "ReturnRadar"
        assert data["environment"] == "test"
        assert "X-Correlation-ID" in resp.headers


def test_correlation_id_preserved_from_header() -> None:
    app = create_app()
    client = TestClient(app)
    resp = client.get("/health", headers={"X-Correlation-ID": "trace-abc-123"})
    assert resp.status_code == 200
    assert resp.headers["X-Correlation-ID"] == "trace-abc-123"
