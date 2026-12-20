import sqlite3
from functools import partial
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app import main
from app.agent_service import stream_analyze_repository
from app.claim_history import issue_claim
from app.repo_service import scan_repository_dir
from app.visitors import COOKIE, Limits

STREAM = "/api/analyze/stream"
CLAIM = "/api/history/claim"
REPORTS = "/api/reports"
PAYLOAD = {"repo_url": "https://github.com/demo/sample", "api_key": "visitor-test-value"}


def test_isolation_and_credentials(monkeypatch, tmp_path):
    keys = []

    def scanner(url, **kwargs):
        clone = tmp_path / "clone"
        clone.mkdir()
        (clone / "hello.py").write_text("print(123)")
        return scan_repository_dir(clone, url, "demo/sample", "clone")

    def factory(config):
        keys.append(config.api_key)

        def create(**kwargs):
            if len(keys) == 2:
                raise RuntimeError(config.api_key)
            message = SimpleNamespace(content="Result " + config.api_key, tool_calls=[])
            return SimpleNamespace(choices=[SimpleNamespace(message=message)])

        return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))

    monkeypatch.setattr(
        main,
        "stream_analyze_repository",
        partial(stream_analyze_repository, scanner=scanner, client_factory=factory),
    )
    with TestClient(main.app) as a, TestClient(main.app) as b:
        first = a.get(REPORTS)
        assert first.json() == []
        assert "HttpOnly" in first.headers["set-cookie"]
        assert "no-store" in first.headers["cache-control"]
        result = a.post(STREAM, json=PAYLOAD)
        assert "event: report" in result.text and PAYLOAD["api_key"] not in result.text
        report = REPORTS + "/" + a.get(REPORTS).json()[0]["id"]
        assert PAYLOAD["api_key"] not in a.get(report).text
        assert b.get(REPORTS).json() == []
        assert b.get(report).status_code == b.delete(report).status_code == 404
        failed = b.post(STREAM, json={**PAYLOAD, "api_key": "second-visitor-value"})
        assert "event: error" in failed.text and "second-visitor-value" not in failed.text
        assert keys == [PAYLOAD["api_key"], "second-visitor-value"]
        assert b.get(REPORTS).json()[0]["status"] == "failed"
        assert len(a.get(REPORTS).json()) == 1
        assert a.delete(report).status_code == 200
        assert len(b.get(REPORTS).json()) == 1


def test_upgrade_single_use_and_expiry():
    with sqlite3.connect(main.DB_PATH) as db:
        db.execute(
            "CREATE TABLE reports (id, repo_url, repo_name, status, steps_json,"
            " markdown_content, created_at)"
        )
        db.execute("INSERT INTO reports VALUES ('old','url','repo','done','[]','preserved','1')")
    with TestClient(main.app) as a, TestClient(main.app) as b:
        assert b.get(REPORTS).json() == []
        code = issue_claim(main.DB_PATH)
        assert a.post(CLAIM, json={"code": code}).status_code == 403
        with sqlite3.connect(main.DB_PATH) as db:
            db.execute("UPDATE history_claim SET expires=0")
        assert a.post(CLAIM, json={"code": code}).status_code == 410
        code = issue_claim(main.DB_PATH)
        assert a.post(CLAIM, json={"code": code}).json() == {"count": 1}
        assert b.post(CLAIM, json={"code": code}).status_code == 410
        assert b.get(REPORTS + "/old").status_code == 404
        assert a.get(REPORTS + "/old").json()["markdown_content"] == "preserved"


def test_shared_quota_and_ip():
    with TestClient(main.app) as a:
        a.get(REPORTS)
        for _ in range(3):
            assert a.post("/api/repos/inspect", json={"repo_url": "invalid"}).status_code == 400
        blocked = a.post(STREAM, json=PAYLOAD)
        assert blocked.status_code == 429 and int(blocked.headers["retry-after"]) > 0
        for _ in range(7):
            a.cookies.clear()
            a.get(REPORTS)
            assert a.cookies.get(COOKIE)
            assert a.post(STREAM, json={}).status_code == 422
        assert a.post(STREAM, json={}, headers={"X-Forwarded-For": "other"}).status_code == 429
        assert a.get(REPORTS).json() == []


def test_concurrency_and_reset(monkeypatch):
    now = 0
    monkeypatch.setattr("app.visitors.time.monotonic", lambda: now)
    limits = Limits()
    assert limits.admit("ip", "a", True) == 0
    assert limits.admit("ip", "b", True) > 0
    limits.release()
    for _ in range(2):
        assert limits.admit("ip", "a", True) == 0
        limits.release()
    assert limits.admit("ip", "a", True) == 600
    now += 600
    assert limits.admit("ip", "a", True) == 0


def test_reject_unsafe_destination_and_validation_echo():
    with TestClient(main.app) as a:
        a.get(REPORTS)
        assert a.post(STREAM, json={**PAYLOAD, "base_url": "http://localhost"}).status_code == 400
        invalid = a.post(STREAM, json={"api_key": PAYLOAD["api_key"]})
        assert invalid.status_code == 422 and PAYLOAD["api_key"] not in invalid.text
        assert a.delete("/api/repos/clones").status_code in (404, 405)
        assert a.get(REPORTS, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403


def test_body_limit_releases_slot():
    with TestClient(main.app) as a:
        a.get(REPORTS)
        large = a.post(STREAM, json={**PAYLOAD, "model": "x" * 17000})
        assert large.status_code == 413
        assert a.post(STREAM, json={}).status_code == 422


def test_disconnect_marks_interrupted_report_failed(tmp_path):
    from app.agent_service import LlmConfig
    from app.report_store import get_report

    stream = stream_analyze_repository(
        PAYLOAD["repo_url"],
        LlmConfig("https://api.openai.com/v1", "dummy", "demo"),
        owner_id="visitor",
        db_path=main.DB_PATH,
    )
    report_id = next(stream)["data"]["report_id"]
    stream.close()
    assert get_report(report_id, owner_id="visitor", db_path=main.DB_PATH).status == "failed"
