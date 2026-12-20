from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.config import DB_PATH
from app.db import get_connection, init_db

_WRITE_LOCK = threading.Lock()


def _execute_write_with_retry(
    db_path: Path,
    sql: str,
    params: tuple[Any, ...] | list[Any],
    retries: int = 3,
) -> int:
    with _WRITE_LOCK:
        for attempt in range(retries):
            try:
                with get_connection(db_path) as conn:
                    cursor = conn.execute(sql, params)
                    conn.commit()
                    return cursor.rowcount
            except sqlite3.OperationalError:
                if attempt == retries - 1:
                    raise
                time.sleep(0.05 * (attempt + 1))
    return 0


@dataclass(frozen=True)
class ReportRecord:
    id: str
    repo_url: str
    repo_name: str
    status: str
    steps: list[dict[str, Any]]
    markdown_content: str
    created_at: str


def _row_to_record(row: Any) -> ReportRecord:
    try:
        steps = json.loads(row["steps_json"])
        if not isinstance(steps, list):
            steps = []
    except json.JSONDecodeError:
        steps = []
    return ReportRecord(
        id=row["id"],
        repo_url=row["repo_url"],
        repo_name=row["repo_name"],
        status=row["status"],
        steps=steps,
        markdown_content=row["markdown_content"],
        created_at=row["created_at"],
    )


def create_report(
    repo_url: str,
    repo_name: str,
    *,
    owner_id: str,
    db_path: Path = DB_PATH,
) -> ReportRecord:
    init_db(db_path)
    report_id = uuid.uuid4().hex[:12]
    created_at = datetime.now(UTC).isoformat()
    _execute_write_with_retry(
        db_path,
        """
        INSERT INTO reports (owner_id,
            id, repo_url, repo_name, status, steps_json, markdown_content, created_at
        )
        VALUES (?, ?, ?, ?, 'running', '[]', '', ?)
        """,
        (owner_id, report_id, repo_url, repo_name, created_at),
    )
    return ReportRecord(
        id=report_id,
        repo_url=repo_url,
        repo_name=repo_name,
        status="running",
        steps=[],
        markdown_content="",
        created_at=created_at,
    )


def update_report(
    report_id: str,
    *,
    status: str | None = None,
    steps: list[dict[str, Any]] | None = None,
    markdown_content: str | None = None,
    owner_id: str,
    db_path: Path = DB_PATH,
) -> None:
    fields: list[str] = []
    values: list[Any] = []
    if status is not None:
        fields.append("status = ?")
        values.append(status)
    if steps is not None:
        fields.append("steps_json = ?")
        values.append(json.dumps(steps, ensure_ascii=False))
    if markdown_content is not None:
        fields.append("markdown_content = ?")
        values.append(markdown_content)

    if not fields:
        return

    values.extend((report_id, owner_id))
    _execute_write_with_retry(
        db_path,
        f"UPDATE reports SET {', '.join(fields)} WHERE id = ? AND owner_id = ?",
        values,
    )


def list_reports(limit: int = 50, *, owner_id: str, db_path: Path = DB_PATH) -> list[ReportRecord]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, repo_url, repo_name, status, steps_json, markdown_content, created_at
            FROM reports
            WHERE owner_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (owner_id, limit),
        ).fetchall()
    return [_row_to_record(row) for row in rows]


def get_report(report_id: str, *, owner_id: str, db_path: Path = DB_PATH) -> ReportRecord | None:
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, repo_url, repo_name, status, steps_json, markdown_content, created_at
            FROM reports
            WHERE id = ? AND owner_id = ?
            """,
            (report_id, owner_id),
        ).fetchone()
    return _row_to_record(row) if row is not None else None


def delete_report(report_id: str, *, owner_id: str, db_path: Path = DB_PATH) -> bool:
    rowcount = _execute_write_with_retry(
        db_path,
        "DELETE FROM reports WHERE id = ? AND owner_id = ?",
        (report_id, owner_id),
    )
    return rowcount > 0
