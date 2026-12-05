from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


@contextmanager
def get_connection(db_path: str) -> Iterator[sqlite3.Connection]:
    """Yield an initialized SQLite connection wrapped in a transaction."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_database(db_path: str) -> None:
    """Create database tables and indexes if they do not exist."""
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with get_connection(db_path) as conn:
        conn.executescript(schema_sql)


def check_database_integrity(db_path: str) -> bool:
    """Run SQLite PRAGMA integrity_check and foreign_key_check."""
    with get_connection(db_path) as conn:
        integrity = conn.execute("PRAGMA integrity_check;").fetchone()
        fk_violations = conn.execute("PRAGMA foreign_key_check;").fetchall()
        return bool(integrity and integrity[0] == "ok" and len(fk_violations) == 0)
