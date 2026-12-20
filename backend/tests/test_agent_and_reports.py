from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from fastapi.testclient import TestClient

from app.agent_service import LlmConfig, stream_analyze_repository
from app.main import app
from app.repo_service import RepoScanResult, scan_repository_dir
from app.report_store import create_report, delete_report, get_report, list_reports, update_report


class _FakeCompletions:
    def __init__(self, responses: list[Any]) -> None:
        self._responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        return self._responses.pop(0)


class _FakeOpenAIClient:
    def __init__(self, responses: list[Any]) -> None:
        self.completions = _FakeCompletions(responses)
        self.chat = SimpleNamespace(completions=self.completions)


def _make_response(content: str | None, tool_calls: list[Any] | None = None) -> Any:
    message = SimpleNamespace(content=content, tool_calls=tool_calls or [])
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def _make_tool_call(call_id: str, name: str, arguments: dict[str, Any]) -> Any:
    return SimpleNamespace(
        id=call_id,
        function=SimpleNamespace(name=name, arguments=json.dumps(arguments)),
    )


def test_report_store_crud(tmp_path: Path) -> None:
    db_file = tmp_path / "reports.db"
    created = create_report(
        "https://github.com/demo/app.git", "demo/app", owner_id="test", db_path=db_file
    )
    assert created.status == "running"

    update_report(
        created.id,
        status="done",
        steps=[{"type": "scan", "title": "done"}],
        markdown_content="# Demo Report",
        owner_id="test",
        db_path=db_file,
    )

    loaded = get_report(created.id, owner_id="test", db_path=db_file)
    assert loaded is not None
    assert loaded.status == "done"
    assert loaded.markdown_content == "# Demo Report"
    assert len(loaded.steps) == 1

    all_reports = list_reports(owner_id="test", db_path=db_file)
    assert len(all_reports) == 1
    assert all_reports[0].id == created.id

    assert delete_report(created.id, owner_id="test", db_path=db_file) is True
    assert get_report(created.id, owner_id="test", db_path=db_file) is None


def test_stream_analyze_repository_runs_tool_loop_persists_and_cleans_up(tmp_path: Path) -> None:
    db_file = tmp_path / "repolens.db"
    clone_dir = tmp_path / "clones" / "c1"
    clone_dir.mkdir(parents=True)
    (clone_dir / "main.py").write_text("def greet():\n    return 'hello'\n", encoding="utf-8")

    def fake_scanner(
        normalized_url: str,
        *,
        base_dir: Path,
        max_core_files: int,
    ) -> RepoScanResult:
        _ = (base_dir, max_core_files)
        return scan_repository_dir(
            repo_dir=clone_dir,
            repo_url=normalized_url,
            repo_name="demo/hello",
            clone_id="c1",
        )

    fake_client = _FakeOpenAIClient(
        responses=[
            _make_response(
                "先搜索 greet 并精读 main.py。",
                tool_calls=[
                    _make_tool_call("tc1", "search_files", {"query": "greet"}),
                    _make_tool_call("tc2", "read_file", {"path": "main.py", "start_line": 1}),
                ],
            ),
            _make_response(
                "# demo/hello 深度拆解报告\n\n"
                "```mermaid\nflowchart TD\n  A[main.py] --> B[greet]\n```\n\n"
                "引用：`main.py:1-2`",
            ),
        ]
    )

    events = list(
        stream_analyze_repository(
            "https://github.com/demo/hello",
            LlmConfig(base_url="https://api.example.com/v1", api_key="sk-test", model="test-model"),
            owner_id="test",
            db_path=db_file,
            clone_base_dir=tmp_path / "clones",
            client_factory=lambda _cfg: fake_client,
            scanner=fake_scanner,
        )
    )

    event_types = [e["event"] for e in events]
    assert event_types[0] == "init"
    assert "step" in event_types
    assert event_types[-1] == "report"

    # Verify tool results were fed back to the model in round 2
    assert len(fake_client.completions.calls) == 2
    second_call_messages = fake_client.completions.calls[1]["messages"]
    tool_messages = [m for m in second_call_messages if m["role"] == "tool"]
    assert len(tool_messages) == 2
    assert "main.py:1: def greet():" in tool_messages[0]["content"]
    assert "1: def greet():" in tool_messages[1]["content"]

    # Verify SQLite persistence
    report_id = events[0]["data"]["report_id"]
    stored = get_report(report_id, owner_id="test", db_path=db_file)
    assert stored is not None
    assert stored.status == "done"
    assert "```mermaid" in stored.markdown_content
    assert len(stored.steps) >= 5

    # Verify temporary clone directory was cleaned up automatically
    assert not clone_dir.exists()


def test_reports_api_endpoints_and_sse_error_event() -> None:
    with TestClient(app) as client:
        resp_list = client.get("/api/reports")
        assert resp_list.status_code == 200
        assert isinstance(resp_list.json(), list)

        resp_404 = client.get("/api/reports/nonexistent-id")
        assert resp_404.status_code == 404

        # Invalid GitHub URL should yield an SSE error event cleanly
        resp_sse = client.post(
            "/api/analyze/stream",
            json={
                "repo_url": "https://gitlab.com/foo/bar",
                "base_url": "https://api.openai.com/v1",
                "api_key": "sk-dummy",
                "model": "gpt-4o-mini",
            },
        )
        assert resp_sse.status_code == 200
        assert "text/event-stream" in resp_sse.headers["content-type"]
        assert "event: error" in resp_sse.text
        assert "GitHub" in resp_sse.text
