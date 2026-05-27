"""SQLite-backed metadata store for locked folders."""
from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from utils import ensure_vault_dir

DB_PATH = ensure_vault_dir() / "vault.db"


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        # If an older schema is present from a previous build, drop and recreate.
        cur = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='locked_folders'"
        )
        if cur.fetchone():
            cols = {r[1] for r in conn.execute("PRAGMA table_info(locked_folders)")}
            if "encrypted_key" not in cols:
                conn.execute("DROP TABLE locked_folders")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS locked_folders (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                original_path   TEXT NOT NULL UNIQUE,
                vault_path      TEXT NOT NULL,
                encrypted_key   BLOB NOT NULL,
                created_at      TEXT NOT NULL,
                status          TEXT NOT NULL DEFAULT 'locked'
            )
            """
        )
        conn.commit()


def add_entry(original_path: str, vault_path: str, encrypted_key: bytes) -> int:
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO locked_folders (original_path, vault_path, encrypted_key, created_at, status)
            VALUES (?, ?, ?, ?, 'locked')
            """,
            (
                original_path,
                vault_path,
                encrypted_key,
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        conn.commit()
        return cur.lastrowid


def remove_entry(entry_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM locked_folders WHERE id = ?", (entry_id,))
        conn.commit()


def get_by_original_path(path: str) -> sqlite3.Row | None:
    with _connect() as conn:
        cur = conn.execute(
            "SELECT * FROM locked_folders WHERE original_path = ? AND status = 'locked'",
            (path,),
        )
        return cur.fetchone()


def get_by_id(entry_id: int) -> sqlite3.Row | None:
    with _connect() as conn:
        cur = conn.execute("SELECT * FROM locked_folders WHERE id = ?", (entry_id,))
        return cur.fetchone()


def list_locked() -> list[sqlite3.Row]:
    with _connect() as conn:
        cur = conn.execute(
            "SELECT * FROM locked_folders WHERE status = 'locked' ORDER BY created_at DESC"
        )
        return list(cur.fetchall())


def is_locked(path: str) -> bool:
    return get_by_original_path(path) is not None
