"""SQLite-хранилище истории запросов, привязанное к пользователю."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from app.schemas import HistoryItem, MeetingAnalysis
from app.services.database import AppDatabase


class HistoryStore:
    """Хранит историю успешных и неуспешных запросов отдельно для каждого user_id."""

    def __init__(
        self,
        max_items_per_user: int = 100,
        db: AppDatabase | None = None,
    ) -> None:
        self._max_items = max_items_per_user
        self._db = db or AppDatabase(":memory:")

    def add_success(
        self,
        user_id: str,
        *,
        text: str,
        analysis: MeetingAnalysis,
        input_tokens: int,
        provider: str,
        model: str,
    ) -> HistoryItem:
        item = HistoryItem(
            id=uuid.uuid4().hex,
            created_at=datetime.now(timezone.utc).isoformat(),
            text=text,
            status="success",
            analysis=analysis,
            input_tokens=input_tokens,
            provider=provider,
            model=model,
        )
        return self._append(user_id, item)

    def add_error(
        self,
        user_id: str,
        *,
        text: str,
        error_code: str,
        error_message: str,
        input_tokens: int | None = None,
    ) -> HistoryItem:
        item = HistoryItem(
            id=uuid.uuid4().hex,
            created_at=datetime.now(timezone.utc).isoformat(),
            text=text,
            status="error",
            error_code=error_code,
            error_message=error_message,
            input_tokens=input_tokens,
        )
        return self._append(user_id, item)

    def _append(self, user_id: str, item: HistoryItem) -> HistoryItem:
        analysis_json = item.analysis.model_dump_json() if item.analysis is not None else None
        with self._db.lock:
            self._db.conn.execute(
                """
                INSERT INTO history_items (
                    id, user_id, created_at, text, status,
                    error_code, error_message, analysis_json,
                    input_tokens, provider, model
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item.id,
                    user_id,
                    item.created_at,
                    item.text,
                    item.status,
                    item.error_code,
                    item.error_message,
                    analysis_json,
                    item.input_tokens,
                    item.provider,
                    item.model,
                ),
            )
            # Ограничиваем количество записей на пользователя
            self._db.conn.execute(
                """
                DELETE FROM history_items
                WHERE user_id = ?
                  AND seq NOT IN (
                      SELECT seq FROM history_items
                      WHERE user_id = ?
                      ORDER BY seq DESC
                      LIMIT ?
                  )
                """,
                (user_id, user_id, self._max_items),
            )
            self._db.conn.commit()
        return item

    def list_items(self, user_id: str) -> list[HistoryItem]:
        with self._db.lock:
            rows = self._db.conn.execute(
                """
                SELECT id, created_at, text, status, error_code, error_message,
                       analysis_json, input_tokens, provider, model
                FROM history_items
                WHERE user_id = ?
                ORDER BY seq DESC
                LIMIT ?
                """,
                (user_id, self._max_items),
            ).fetchall()

        result: list[HistoryItem] = []
        for row in rows:
            analysis = (
                MeetingAnalysis.model_validate_json(row["analysis_json"])
                if row["analysis_json"]
                else None
            )
            result.append(
                HistoryItem(
                    id=row["id"],
                    created_at=row["created_at"],
                    text=row["text"],
                    status=row["status"],
                    error_code=row["error_code"],
                    error_message=row["error_message"],
                    analysis=analysis,
                    input_tokens=row["input_tokens"],
                    provider=row["provider"],
                    model=row["model"],
                )
            )
        return result

    def delete_item(self, user_id: str, item_id: str) -> tuple[bool, int]:
        with self._db.lock:
            cursor = self._db.conn.execute(
                "DELETE FROM history_items WHERE user_id = ? AND id = ?",
                (user_id, item_id),
            )
            self._db.conn.commit()
            remaining_row = self._db.conn.execute(
                "SELECT COUNT(*) AS cnt FROM history_items WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            remaining = int(remaining_row["cnt"]) if remaining_row else 0
            return cursor.rowcount > 0, remaining

    def clear_user(self, user_id: str) -> int:
        with self._db.lock:
            cursor = self._db.conn.execute(
                "DELETE FROM history_items WHERE user_id = ?",
                (user_id,),
            )
            self._db.conn.commit()
            return cursor.rowcount