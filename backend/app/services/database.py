"""Потокобезопасная обёртка над встроенным SQLite для истории, лимитов и метаданных."""

from __future__ import annotations

import secrets
import sqlite3
import threading
from pathlib import Path

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS app_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rate_limit_events (
    token TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    created_at REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_rate_user_time
    ON rate_limit_events (user_id, created_at);

CREATE INDEX IF NOT EXISTS idx_rate_time
    ON rate_limit_events (created_at);

CREATE TABLE IF NOT EXISTS history_items (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    id TEXT NOT NULL UNIQUE,
    user_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    text TEXT NOT NULL,
    status TEXT NOT NULL,
    error_code TEXT,
    error_message TEXT,
    analysis_json TEXT,
    input_tokens INTEGER,
    provider TEXT,
    model TEXT
);

CREATE INDEX IF NOT EXISTS idx_history_user_seq
    ON history_items (user_id, seq DESC);

CREATE TABLE IF NOT EXISTS user_settings (
    user_id TEXT PRIMARY KEY,
    provider TEXT NOT NULL DEFAULT 'gemini',
    api_key TEXT,
    model TEXT,
    base_url TEXT,
    proxy_target TEXT,
    updated_at TEXT NOT NULL
);
"""


class AppDatabase:
    """Хранит соединение SQLite (файл или :memory:) и синхронизирует доступ через Lock."""

    def __init__(self, path: str | Path = ":memory:") -> None:
        self.path = str(path)
        self.lock = threading.Lock()

        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)

        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row

        with self.lock:
            if self.path != ":memory:":
                self.conn.execute("PRAGMA journal_mode=WAL;")
                self.conn.execute("PRAGMA busy_timeout=5000;")
            self.conn.executescript(_SCHEMA_SQL)
            self.conn.commit()

    def get_or_create_session_secret(self) -> str:
        """Возвращает устойчивый секрет подписи cookie, сохраняя его между рестартами."""
        with self.lock:
            row = self.conn.execute(
                "SELECT value FROM app_meta WHERE key = ?",
                ("session_secret",),
            ).fetchone()
            if row is not None and row["value"]:
                return str(row["value"])

            generated = secrets.token_hex(32)
            self.conn.execute(
                "INSERT INTO app_meta (key, value) VALUES (?, ?)",
                ("session_secret", generated),
            )
            self.conn.commit()
            return generated

    def close(self) -> None:
        with self.lock:
            self.conn.close()
