"""SQLite rate-limiter: часовой лимит на пользователя + глобальный дневной на всех."""

from __future__ import annotations

import math
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass

from app.config import LimitsConfig
from app.schemas import LimitsSnapshot
from app.services.database import AppDatabase

HOUR_SECONDS = 3600
DAY_SECONDS = 86400


@dataclass(frozen=True)
class RateLimitReservation:
    """Временная бронь слота; откатывается через rollback(), если запрос завершился ошибкой."""

    token: str
    user_id: str
    timestamp: float


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    limit_type: str | None
    retry_after_seconds: int
    snapshot: LimitsSnapshot
    reservation: RateLimitReservation | None = None


class RateLimiter:
    """Управляет персональным часовым лимитом и общим глобальным дневным лимитом в SQLite."""

    def __init__(
        self,
        limits: LimitsConfig,
        clock: Callable[[], float] | None = None,
        db: AppDatabase | None = None,
    ) -> None:
        self._limits = limits
        self._clock = clock or time.time
        self._db = db or AppDatabase(":memory:")

    @property
    def limits(self) -> LimitsConfig:
        return self._limits

    def _prune_unlocked(self, now: float) -> None:
        cutoff = now - DAY_SECONDS
        self._db.conn.execute(
            "DELETE FROM rate_limit_events WHERE created_at <= ?",
            (cutoff,),
        )

    def _build_snapshot_unlocked(self, user_id: str, now: float) -> LimitsSnapshot:
        self._prune_unlocked(now)
        hour_cutoff = now - HOUR_SECONDS

        hour_row = self._db.conn.execute(
            """
            SELECT COUNT(*) AS cnt, MIN(created_at) AS oldest
            FROM rate_limit_events
            WHERE user_id = ? AND created_at > ?
            """,
            (user_id, hour_cutoff),
        ).fetchone()

        day_row = self._db.conn.execute(
            """
            SELECT COUNT(*) AS cnt, MIN(created_at) AS oldest
            FROM rate_limit_events
            WHERE created_at > ?
            """,
            (now - DAY_SECONDS,),
        ).fetchone()

        used_hour = int(hour_row["cnt"]) if hour_row else 0
        used_day = int(day_row["cnt"]) if day_row else 0

        remaining_hour = max(0, self._limits.max_requests_per_hour - used_hour)
        remaining_day = max(0, self._limits.max_requests_per_day - used_day)

        reset_hour = 0
        if hour_row and hour_row["oldest"] is not None:
            reset_hour = max(1, math.ceil(float(hour_row["oldest"]) + HOUR_SECONDS - now))

        reset_day = 0
        if day_row and day_row["oldest"] is not None:
            reset_day = max(1, math.ceil(float(day_row["oldest"]) + DAY_SECONDS - now))

        return LimitsSnapshot(
            max_tokens_per_request=self._limits.max_tokens_per_request,
            max_requests_per_hour=self._limits.max_requests_per_hour,
            max_requests_per_day=self._limits.max_requests_per_day,
            used_this_hour=used_hour,
            used_today=used_day,
            remaining_this_hour=remaining_hour,
            remaining_today=remaining_day,
            reset_hour_seconds=reset_hour,
            reset_day_seconds=reset_day,
            tokenizer_encoding=self._limits.tokenizer_encoding,
            is_daily_global=True,
        )

    def get_snapshot(self, user_id: str) -> LimitsSnapshot:
        with self._db.lock:
            snapshot = self._build_snapshot_unlocked(user_id, self._clock())
            self._db.conn.commit()
            return snapshot

    def reserve(self, user_id: str) -> RateLimitDecision:
        """Атомарно проверяет лимиты и бронирует слот в SQLite до завершения запроса к модели."""
        with self._db.lock:
            now = self._clock()
            snapshot = self._build_snapshot_unlocked(user_id, now)

            if snapshot.used_this_hour >= self._limits.max_requests_per_hour:
                self._db.conn.commit()
                return RateLimitDecision(
                    allowed=False,
                    limit_type="hour",
                    retry_after_seconds=snapshot.reset_hour_seconds or 1,
                    snapshot=snapshot,
                )

            if snapshot.used_today >= self._limits.max_requests_per_day:
                self._db.conn.commit()
                return RateLimitDecision(
                    allowed=False,
                    limit_type="day",
                    retry_after_seconds=snapshot.reset_day_seconds or 1,
                    snapshot=snapshot,
                )

            token = uuid.uuid4().hex
            self._db.conn.execute(
                "INSERT INTO rate_limit_events (token, user_id, created_at) VALUES (?, ?, ?)",
                (token, user_id, now),
            )
            self._db.conn.commit()

            reservation = RateLimitReservation(token=token, user_id=user_id, timestamp=now)
            updated = self._build_snapshot_unlocked(user_id, now)
            return RateLimitDecision(
                allowed=True,
                limit_type=None,
                retry_after_seconds=0,
                snapshot=updated,
                reservation=reservation,
            )

    def consume(self, user_id: str) -> RateLimitDecision:
        """Алиас для немедленного списания слота (удобно в тестах)."""
        return self.reserve(user_id)

    def rollback(self, reservation: RateLimitReservation | None) -> LimitsSnapshot | None:
        """Освобождает ранее забронированный слот, если обработка завершилась ошибкой."""
        if reservation is None:
            return None
        with self._db.lock:
            self._db.conn.execute(
                "DELETE FROM rate_limit_events WHERE token = ?",
                (reservation.token,),
            )
            self._db.conn.commit()
            return self._build_snapshot_unlocked(reservation.user_id, self._clock())

    def reset(self) -> None:
        """Сброс состояния (удобно в тестах)."""
        with self._db.lock:
            self._db.conn.execute("DELETE FROM rate_limit_events")
            self._db.conn.commit()