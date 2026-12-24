"""Тесты персональных настроек (BYOK): сохранение, маскировка ключа, обход лимитов и сброс в демо."""

from fastapi.testclient import TestClient

from app.config import LimitsConfig, Settings
from app.main import create_app
from app.services.database import AppDatabase
from app.services.history_store import HistoryStore
from app.services.llm_provider import MockLLMProvider
from app.services.rate_limiter import RateLimiter
from app.services.settings_store import UserSettingsStore
from app.services.token_counter import TokenCounter


def test_user_settings_saved_masked_isolated_and_reset():
    db = AppDatabase(":memory:")
    app = create_app(
        settings=Settings(llm_provider="mock", database_path=":memory:"),
        llm_provider=MockLLMProvider(),
        rate_limiter=RateLimiter(LimitsConfig(), db=db),
        history_store=HistoryStore(db=db),
        settings_store=UserSettingsStore(db=db),
        database=db,
    )
    user_a = TestClient(app)
    user_b = TestClient(app)

    # По умолчанию демо-режим
    initial = user_a.get("/api/settings").json()
    assert initial["using_custom_key"] is False
    assert initial["has_custom_api_key"] is False

    # Сохраняем свой ключ OpenAI-совместимого провайдера для User A
    saved = user_a.put(
        "/api/settings",
        json={
            "provider": "openai",
            "api_key": "sk-secret-key-9876",
            "model": "deepseek-chat",
            "base_url": "https://api.deepseek.com/v1",
            "proxy_target": "",
        },
    )
    assert saved.status_code == 200
    body = saved.json()
    assert body["provider"] == "openai"
    assert body["has_custom_api_key"] is True
    assert body["using_custom_key"] is True
    assert body["api_key_masked"] == "••••••••9876"
    # Сырой ключ НИКОГДА не возвращается клиенту
    assert "sk-secret-key-9876" not in saved.text

    # Повторное сохранение с пустым api_key не затирает существующий ключ
    updated = user_a.put(
        "/api/settings",
        json={
            "provider": "openai",
            "api_key": None,
            "model": "gpt-4o",
            "base_url": "https://api.openai.com/v1",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["has_custom_api_key"] is True
    assert updated.json()["api_key_masked"] == "••••••••9876"
    assert updated.json()["model"] == "gpt-4o"

    # Настройки User B полностью изолированы
    b_settings = user_b.get("/api/settings").json()
    assert b_settings["using_custom_key"] is False
    assert b_settings["has_custom_api_key"] is False

    # Удаляем свой ключ и возвращаемся на демо-режим
    reset = user_a.delete("/api/settings")
    assert reset.status_code == 200
    assert reset.json()["using_custom_key"] is False
    assert reset.json()["has_custom_api_key"] is False


def test_custom_key_does_not_consume_or_hit_demo_limits(monkeypatch):
    db = AppDatabase(":memory:")
    limits = LimitsConfig(max_tokens_per_request=30000, max_requests_per_hour=1, max_requests_per_day=1)
    app = create_app(
        settings=Settings(
            llm_provider="mock",
            max_tokens_per_request=30000,
            max_requests_per_hour=1,
            max_requests_per_day=1,
            database_path=":memory:",
        ),
        llm_provider=MockLLMProvider(),
        rate_limiter=RateLimiter(limits, db=db),
        token_counter=TokenCounter("cl100k_base"),
        history_store=HistoryStore(db=db),
        settings_store=UserSettingsStore(db=db),
        database=db,
    )

    from app.services import llm_provider as provider_mod

    async def fake_generate_xml(self, system_prompt: str, transcript: str) -> str:
        return (
            "<meeting_analysis>"
            "<summary>Ответ через собственный ключ.</summary>"
            "<tasks></tasks>"
            "</meeting_analysis>"
        )

    monkeypatch.setattr(provider_mod.OpenAICompatibleLLMProvider, "generate_xml", fake_generate_xml)

    client = TestClient(app)
    client.put(
        "/api/settings",
        json={
            "provider": "openai",
            "api_key": "sk-user-own-key",
            "model": "deepseek-chat",
        },
    )

    # Делаем 3 запроса при лимите 1/час и 1/день — все должны пройти и не тронуть счётчики!
    for _ in range(3):
        resp = client.post("/api/summarize", json={"text": "Встреча со своим ключом."})
        assert resp.status_code == 200
        assert resp.json()["limits"]["using_custom_key"] is True
        assert resp.json()["limits"]["used_this_hour"] == 0
        assert resp.json()["limits"]["used_today"] == 0
        assert resp.json()["provider"] == "openai"


def test_settings_rejects_non_http_url_scheme():
    db = AppDatabase(":memory:")
    app = create_app(
        settings=Settings(llm_provider="mock", database_path=":memory:"),
        llm_provider=MockLLMProvider(),
        database=db,
    )
    client = TestClient(app)
    resp = client.put(
        "/api/settings",
        json={"provider": "openai", "base_url": "javascript:alert(1)"},
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "INVALID_URL"
