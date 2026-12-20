import pytest

from app import main


@pytest.fixture(autouse=True)
def isolated_storage(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "api.db")
    monkeypatch.setattr(main.app, "middleware_stack", None)
