import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from app.config import DATA_DIR, DB_PATH, TMP_CLONE_DIR


def ensure_runtime_dirs(db_path: Path = DB_PATH, clone_dir: Path = TMP_CLONE_DIR) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    clone_dir.mkdir(parents=True, exist_ok=True)


def init_db(db_path: Path = DB_PATH) -> None:
    ensure_runtime_dirs(db_path=db_path)
    with sqlite3.connect(db_path, timeout=30.0) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reports (
                id TEXT PRIMARY KEY,
                repo_url TEXT NOT NULL,
                repo_name TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('running', 'done', 'failed')),
                steps_json TEXT NOT NULL DEFAULT '[]',
                markdown_content TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute("BEGIN IMMEDIATE")
        if not any(row[1] == "owner_id" for row in conn.execute("PRAGMA table_info(reports)")):
            conn.execute("ALTER TABLE reports ADD COLUMN owner_id TEXT")
        conn.execute("CREATE INDEX IF NOT EXISTS reports_owner ON reports(owner_id, created_at)")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS history_claim ("
            "id INTEGER PRIMARY KEY CHECK(id=1), digest TEXT NOT NULL, expires INTEGER NOT NULL)"
        )
        conn.commit()


@contextmanager
def get_connection(db_path: Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=5000;")
    try:
        yield conn
    finally:
        conn.close()
