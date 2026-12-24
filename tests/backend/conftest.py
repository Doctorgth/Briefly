"""Общие фикстуры для pytest-тестов бэкенда (всегда с локальными моками)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import LimitsConfig, Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services.database import AppDatabase  # noqa: E402
from app.services.history_store import HistoryStore  # noqa: E402
from app.services.database import AppDatabase  # noqa: E402
from app.services.history_store import HistoryStore  # noqa: E402
from app.services.llm_provider import MockLLMProvider  # noqa: E402
from app.services.rate_limiter import RateLimiter  # noqa: E402
from app.services.token_counter import TokenCounter  # noqa: E402


class FakeClock:
    """Управляемые часы для мгновенного тестирования скользящих окон."""

    def __init__(self, start: float = 1_700_000_000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def fake_clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def make_test_client(fake_clock: FakeClock):
    """Создаёт TestClient с настраиваемыми лимитами и локальным mock-провайдером."""

    def _factory(
        *,
        max_tokens_per_request: int = 30000,
        max_requests_per_hour: int = 20,
        max_requests_per_day: int = 60,
        llm_provider=None,
        trust_proxy_headers: bool = False,
    ) -> tuple[TestClient, RateLimiter]:
        limits = LimitsConfig(
            max_tokens_per_request=max_tokens_per_request,
            max_requests_per_hour=max_requests_per_hour,
            max_requests_per_day=max_requests_per_day,
            tokenizer_encoding="cl100k_base",
        )
        settings = Settings(
            llm_provider="mock",
            max_tokens_per_request=max_tokens_per_request,
            max_requests_per_hour=max_requests_per_hour,
            max_requests_per_day=max_requests_per_day,
            trust_proxy_headers=trust_proxy_headers,
        )
        db = AppDatabase(":memory:")
        limiter = RateLimiter(limits, clock=fake_clock, db=db)
        history = HistoryStore(db=db)
        provider = llm_provider or MockLLMProvider()
        counter = TokenCounter("cl100k_base")
        app = create_app(
            settings=settings,
            llm_provider=provider,
            rate_limiter=limiter,
            token_counter=counter,
            history_store=history,
            database=db,
        )
        return TestClient(app), limiter

    return _factory
