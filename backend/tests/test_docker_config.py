"""Validate Docker Compose topology and environment template parity."""

from pathlib import Path

import yaml

from app.core.config import Settings

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_docker_compose_defines_required_services() -> None:
    compose_path = REPO_ROOT / "docker-compose.yml"
    assert compose_path.exists()
    data = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
    services = data.get("services", {})
    for expected in ("postgres", "redis", "backend", "frontend"):
        assert expected in services
    assert services["postgres"]["image"].startswith("postgres:16")
    assert services["redis"]["image"].startswith("redis:7")


def test_env_example_parses_into_settings() -> None:
    env_path = REPO_ROOT / ".env.example"
    assert env_path.exists()
    settings = Settings(_env_file=env_path)
    assert settings.app_name == "ReturnRadar"
    assert settings.database_url.startswith("postgresql+psycopg://")
    assert settings.redis_url.startswith("redis://")
