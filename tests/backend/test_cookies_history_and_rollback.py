"""Тесты cookie-пользователей, глобального дневного лимита, отката при ошибках и истории."""

import asyncio

from fastapi.testclient import TestClient

from app.config import LimitsConfig, Settings
from app.main import create_app
from app.services.database import AppDatabase
from app.services.database import AppDatabase
from app.services.history_store import HistoryStore
from app.services.llm_provider import LLMProvider, LLMProviderError, MockLLMProvider
from app.services.rate_limiter import RateLimiter
from app.services.session import SessionManager
from app.services.token_counter import TokenCounter
from tests.backend.conftest import FakeClock


class ToggleFailProvider(LLMProvider):
    provider_name = "mock"
    model_name = "mock-toggle"

    def __init__(self) -> None:
        self.mode: str = "ok"

    async def generate_xml(self, system_prompt: str, transcript: str) -> str:
        if self.mode == "timeout":
            raise LLMProviderError("PROVIDER_TIMEOUT", "Таймаут модели", status_code=504)
        if self.mode == "bad_xml":
            return "Невалидный ответ без XML"
        return (
            "<meeting_analysis>"
            "<summary>Успешное резюме.</summary>"
            "<tasks><task><title>Сделать отчёт</title><assignee>Аня</assignee><deadline></deadline></task></tasks>"
            "</meeting_analysis>"
        )


def _build_shared_app(
    *,
    max_per_hour: int = 2,
    max_per_day: int = 3,
    provider: LLMProvider | None = None,
):
    clock = FakeClock()
    limits = LimitsConfig(
        max_tokens_per_request=30000,
        max_requests_per_hour=max_per_hour,
        max_requests_per_day=max_per_day,
    )
    settings = Settings(
        llm_provider="mock",
        max_tokens_per_request=30000,
        max_requests_per_hour=max_per_hour,
        max_requests_per_day=max_per_day,
        session_secret="test-secret-key",
    )
    db = AppDatabase(":memory:")
    app = create_app(
        settings=settings,
        llm_provider=provider or MockLLMProvider(),
        rate_limiter=RateLimiter(limits, clock=clock, db=db),
        token_counter=TokenCounter("cl100k_base"),
        history_store=HistoryStore(db=db),
        session_manager=SessionManager(secret="test-secret-key"),
        database=db,
    )
    return app, clock


def test_per_user_hourly_limit_isolated_and_global_daily_shared():
    app, _ = _build_shared_app(max_per_hour=2, max_per_day=3)

    user_a = TestClient(app)
    user_b = TestClient(app)

    # User A делает 2 запроса -> исчерпывает СВОЙ часовой лимит (2/2), глобальный (2/3)
    assert user_a.post("/api/summarize", json={"text": "Встреча A1"}).status_code == 200
    assert user_a.post("/api/summarize", json={"text": "Встреча A2"}).status_code == 200
    a3 = user_a.post("/api/summarize", json={"text": "Встреча A3"})
    assert a3.status_code == 429
    assert a3.json()["error"]["code"] == "HOURLY_RATE_LIMIT_EXCEEDED"

    # User B всё ещё имеет свой часовой лимит (0/2) и видит глобальный счётчик (2/3)!
    b_limits = user_b.get("/api/limits").json()
    assert b_limits["used_this_hour"] == 0
    assert b_limits["used_today"] == 2
    assert b_limits["is_daily_global"] is True

    # User B делает 1 запрос -> глобальный дневной достигает 3/3
    assert user_b.post("/api/summarize", json={"text": "Встреча B1"}).status_code == 200

    # Теперь даже User B (у которого 1/2 в час) упирается в ОБЩИЙ дневной лимит (3/3)
    b2 = user_b.post("/api/summarize", json={"text": "Встреча B2"})
    assert b2.status_code == 429
    assert b2.json()["error"]["code"] == "DAILY_RATE_LIMIT_EXCEEDED"


def test_failed_requests_do_not_burn_hourly_or_global_limits():
    provider = ToggleFailProvider()
    app, _ = _build_shared_app(max_per_hour=1, max_per_day=1, provider=provider)
    client = TestClient(app)

    # 1. Таймаут провайдера — лимиты НЕ списываются
    provider.mode = "timeout"
    r_timeout = client.post("/api/summarize", json={"text": "Тест таймаута"})
    assert r_timeout.status_code == 504
    assert r_timeout.json()["error"]["limits"]["used_this_hour"] == 0
    assert r_timeout.json()["error"]["limits"]["used_today"] == 0

    # 2. Битый XML — лимиты НЕ списываются
    provider.mode = "bad_xml"
    r_bad = client.post("/api/summarize", json={"text": "Тест битого XML"})
    assert r_bad.status_code == 502
    assert r_bad.json()["error"]["limits"]["used_this_hour"] == 0
    assert r_bad.json()["error"]["limits"]["used_today"] == 0

    # 3. Успешный запрос — теперь оба счётчика стали 1/1
    provider.mode = "ok"
    r_ok = client.post("/api/summarize", json={"text": "Успешная встреча"})
    assert r_ok.status_code == 200
    assert r_ok.json()["limits"]["used_this_hour"] == 1
    assert r_ok.json()["limits"]["used_today"] == 1

    # В истории видны все 3 записи (1 успех + 2 ошибки с причинами)
    items = client.get("/api/history").json()["items"]
    assert len(items) == 3
    assert items[0]["status"] == "success"
    assert items[0]["analysis"]["summary"] == "Успешное резюме."
    assert items[1]["status"] == "error"
    assert items[1]["error_code"] == "INVALID_MODEL_RESPONSE"
    assert items[2]["status"] == "error"
    assert items[2]["error_code"] == "PROVIDER_TIMEOUT"


def test_active_job_visible_in_limits_during_processing_and_cleared_after():
    import threading

    started = threading.Event()
    release = threading.Event()

    class SlowProvider(LLMProvider):
        provider_name = "mock"
        model_name = "mock-slow"

        async def generate_xml(self, system_prompt: str, transcript: str) -> str:
            started.set()
            # Ждём сигнала в отдельном потоке, чтобы не блокировать event loop
            while not release.is_set():
                await asyncio.sleep(0.01)
            return (
                "<meeting_analysis>"
                "<summary>Готово после обновления страницы.</summary>"
                "<tasks></tasks>"
                "</meeting_analysis>"
            )

    app, _ = _build_shared_app(max_per_hour=5, max_per_day=10, provider=SlowProvider())
    client = TestClient(app)

    # Получаем cookie заранее, чтобы оба потока действовали от одного пользователя
    assert client.get("/api/limits").status_code == 200
    response_holder: dict[str, object] = {}

    def run_request():
        response_holder["resp"] = client.post(
            "/api/summarize",
            json={"text": "Длинный созвон в процессе"},
        )

    worker = threading.Thread(target=run_request)
    worker.start()

    assert started.wait(timeout=3.0)
    mid_limits = client.get("/api/limits").json()
    assert mid_limits["active_job"] is not None
    assert mid_limits["active_job"]["text"] == "Длинный созвон в процессе"
    assert mid_limits["used_this_hour"] == 1

    release.set()
    worker.join(timeout=3.0)

    final_resp = response_holder["resp"]
    assert final_resp.status_code == 200  # type: ignore[attr-defined]
    after_limits = client.get("/api/limits").json()
    assert after_limits["active_job"] is None
    assert after_limits["used_this_hour"] == 1


def test_history_isolated_per_user_and_delete_clear():
    app, _ = _build_shared_app(max_per_hour=10, max_per_day=20)
    user_a = TestClient(app)
    user_b = TestClient(app)

    assert user_a.post("/api/summarize", json={"text": "Секретная встреча A"}).status_code == 200
    assert user_b.post("/api/summarize", json={"text": "Встреча B"}).status_code == 200

    a_items = user_a.get("/api/history").json()["items"]
    b_items = user_b.get("/api/history").json()["items"]
    assert len(a_items) == 1
    assert len(b_items) == 1
    assert a_items[0]["text"] == "Секретная встреча A"

    # User B не может удалить чужую запись User A
    forbidden = user_b.delete(f"/api/history/{a_items[0]['id']}")
    assert forbidden.status_code == 404
    assert len(user_a.get("/api/history").json()["items"]) == 1

    # User A удаляет свою запись
    deleted = user_a.delete(f"/api/history/{a_items[0]['id']}")
    assert deleted.status_code == 200
    assert deleted.json()["remaining_count"] == 0

    # User B очищает свою историю
    assert user_b.delete("/api/history").status_code == 200
    assert user_b.get("/api/history").json()["items"] == []
