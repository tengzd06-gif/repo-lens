"""Run from backend with python -m app.claim_history on the owner's computer."""

import hashlib
import secrets
import time
import webbrowser
from pathlib import Path

from app.config import DB_PATH
from app.db import get_connection, init_db


def issue_claim(path: Path) -> str:
    init_db(path)
    code = secrets.token_urlsafe(32)
    with get_connection(path) as conn, conn:
        if not conn.execute("SELECT 1 FROM reports WHERE owner_id IS NULL LIMIT 1").fetchone():
            raise SystemExit("没有待绑定的旧报告。")
        conn.execute(
            "INSERT OR REPLACE INTO history_claim VALUES(1, ?, ?)",
            (hashlib.sha256(code.encode()).hexdigest(), int(time.time()) + 600),
        )
    return code


def claim_history(path: Path, code: str, owner: str) -> int:
    with get_connection(path) as conn, conn:
        consumed = conn.execute(
            "DELETE FROM history_claim WHERE digest=? AND expires>?",
            (hashlib.sha256(code.encode()).hexdigest(), int(time.time())),
        )
        if not consumed.rowcount:
            return 0
        return conn.execute(
            "UPDATE reports SET owner_id=? WHERE owner_id IS NULL", (owner,)
        ).rowcount


if __name__ == "__main__":
    code = issue_claim(DB_PATH)
    if not webbrowser.open("http://localhost:5173/#claim=" + code):
        raise SystemExit("无法打开默认浏览器，请检查后重试。")
