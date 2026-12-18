from pathlib import Path

from fastapi.testclient import TestClient

from app.db import get_connection, init_db
from app.main import app


def test_init_db_creates_reports_table(tmp_path: Path) -> None:
    db_file = tmp_path / "test_repolens.db"
    init_db(db_file)

    with get_connection(db_file) as conn:
        row = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'reports'"
        ).fetchone()
    assert row is not None
    assert row["name"] == "reports"


def test_health_endpoint() -> None:
    with TestClient(app) as client:
        resp = client.get("/api/health")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "repolens-backend"
    assert payload["db_ready"] is True
    assert payload["max_core_source_files"] == 200
