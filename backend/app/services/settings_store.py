"""SQLite-хранилище персональных настроек LLM (BYOK), привязанное к cookie-пользователю."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal

from app.services.database import AppDatabase


@dataclass(frozen=True)
class StoredUserSettings:
    user_id: str
    provider: Literal["gemini", "openai"]
    api_key: str | None
    model: str | None
    base_url: str | None
    proxy_target: str | None
    updated_at: str

    @property
    def has_custom_api_key(self) -> bool:
        return bool(self.api_key and self.api_key.strip())


def mask_api_key(api_key: str | None) -> str | None:
    if not api_key:
        return None
    cleaned = api_key.strip()
    if not cleaned:
        return None
    if len(cleaned) <= 6:
        return "••••••"
    return "••••••••" + cleaned[-4:]


def _normalize_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


class UserSettingsStore:
    """Хранит персонального провайдера, ключ, модель и URL/прокси в SQLite."""

    def __init__(self, db: AppDatabase | None = None) -> None:
        self._db = db or AppDatabase(":memory:")

    def get(self, user_id: str) -> StoredUserSettings | None:
        with self._db.lock:
            row = self._db.conn.execute(
                """
                SELECT user_id, provider, api_key, model, base_url, proxy_target, updated_at
                FROM user_settings
                WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()
        if row is None:
            return None
        provider: Literal["gemini", "openai"] = (
            "openai" if row["provider"] == "openai" else "gemini"
        )
        return StoredUserSettings(
            user_id=row["user_id"],
            provider=provider,
            api_key=row["api_key"],
            model=row["model"],
            base_url=row["base_url"],
            proxy_target=row["proxy_target"],
            updated_at=row["updated_at"],
        )

    def upsert(
        self,
        user_id: str,
        *,
        provider: Literal["gemini", "openai"],
        api_key: str | None,
        model: str | None,
        base_url: str | None,
        proxy_target: str | None,
    ) -> StoredUserSettings:
        existing = self.get(user_id)
        # Если в форме ключ оставили пустым — сохраняем ранее введённый ключ пользователя
        cleaned_key = _normalize_optional(api_key)
        resolved_key = cleaned_key if cleaned_key is not None else (existing.api_key if existing else None)
        resolved_model = _normalize_optional(model)
        resolved_base_url = _normalize_optional(base_url)
        resolved_proxy_target = _normalize_optional(proxy_target)
        now_iso = datetime.now(timezone.utc).isoformat()

        with self._db.lock:
            self._db.conn.execute(
                """
                INSERT INTO user_settings (
                    user_id, provider, api_key, model, base_url, proxy_target, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    provider = excluded.provider,
                    api_key = excluded.api_key,
                    model = excluded.model,
                    base_url = excluded.base_url,
                    proxy_target = excluded.proxy_target,
                    updated_at = excluded.updated_at
                """,
                (
                    user_id,
                    provider,
                    resolved_key,
                    resolved_model,
                    resolved_base_url,
                    resolved_proxy_target,
                    now_iso,
                ),
            )
            self._db.conn.commit()

        return StoredUserSettings(
            user_id=user_id,
            provider=provider,
            api_key=resolved_key,
            model=resolved_model,
            base_url=resolved_base_url,
            proxy_target=resolved_proxy_target,
            updated_at=now_iso,
        )

    def delete(self, user_id: str) -> bool:
        with self._db.lock:
            cursor = self._db.conn.execute(
                "DELETE FROM user_settings WHERE user_id = ?",
                (user_id,),
            )
            self._db.conn.commit()
            return cursor.rowcount > 0
