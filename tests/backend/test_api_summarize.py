"""Интеграционные тесты /api/summarize с локальными моками ответов и ошибок LLM."""

import asyncio

import httpx
import pytest

from app.services.llm_provider import (
    GeminiLLMProvider,
    LLMProvider,
    LLMProviderError,
    MockLLMProvider,
)


class FailingProvider(LLMProvider):
    provider_name = "mock"
    model_name = "mock-fail"

    def __init__(self, error: LLMProviderError) -> None:
        self._error = error

    async def generate_xml(self, system_prompt: str, transcript: str) -> str:
        raise self._error


def test_summarize_happy_path_updates_limits_and_preserves_optional_deadlines(make_test_client):
    client, _ = make_test_client()

    resp = client.post(
        "/api/summarize",
        json={
            "text": "Договорились выпустить первую версию в пятницу. Аня подготовит макет, Борис проверит форму."
        },
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["analysis"]["summary"] == "Команда договорилась выпустить первую версию в пятницу."
    tasks = data["analysis"]["tasks"]
    assert len(tasks) == 2
    assert tasks[0] == {"title": "Подготовить макет", "assignee": "Аня", "deadline": None}
    assert tasks[1] == {"title": "Проверить форму", "assignee": "Борис", "deadline": None}
    assert data["limits"]["used_this_hour"] == 1
    assert data["limits"]["remaining_this_hour"] == 19
    assert data["limits"]["used_today"] == 1
    assert data["limits"]["remaining_today"] == 59


def test_summarize_without_tasks_returns_empty_list(make_test_client):
    client, _ = make_test_client()
    resp = client.post("/api/summarize", json={"text": "Поговорили о погоде, задач не ставили."})
    assert resp.status_code == 200
    assert resp.json()["analysis"]["tasks"] == []


def test_summarize_handles_malformed_xml_from_model(make_test_client):
    bad_provider = MockLLMProvider(canned_xml="Извините, я забыл XML теги и пишу просто текст")
    client, _ = make_test_client(llm_provider=bad_provider)

    resp = client.post("/api/summarize", json={"text": "Обычная встреча."})
    assert resp.status_code == 502
    assert resp.json()["error"]["code"] == "INVALID_MODEL_RESPONSE"


def test_summarize_handles_provider_timeout_gracefully(make_test_client):
    failing = FailingProvider(
        LLMProviderError(
            code="PROVIDER_TIMEOUT",
            message="Модель не успела ответить вовремя.",
            status_code=504,
        )
    )
    client, _ = make_test_client(llm_provider=failing)

    resp = client.post("/api/summarize", json={"text": "Встреча с задержкой."})
    assert resp.status_code == 504
    body = resp.json()
    assert body["error"]["code"] == "PROVIDER_TIMEOUT"
    assert "не успела" in body["error"]["message"]


def test_summarize_handles_missing_api_key_without_leaking_secrets(make_test_client):
    failing = FailingProvider(
        LLMProviderError(
            code="API_KEY_NOT_CONFIGURED",
            message="API-ключ Gemini не настроен на сервере.",
            status_code=503,
        )
    )
    client, _ = make_test_client(llm_provider=failing)

    resp = client.post("/api/summarize", json={"text": "Тестовая встреча."})
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "API_KEY_NOT_CONFIGURED"
    assert "REPLACE_WITH" not in resp.text


def test_security_headers_are_set(make_test_client):
    client, _ = make_test_client()
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"


def test_gemini_provider_handles_503_high_demand():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=503,
            json={
                "error": {
                    "code": 503,
                    "message": "This model is currently experiencing high demand. Please try again later.",
                }
            },
        )

    provider = GeminiLLMProvider(
        api_key="AIzaTestKey123456",
        model_name="gemini-3.8-flash",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(LLMProviderError) as exc_info:
        asyncio.run(provider.generate_xml("system", "transcript"))

    assert exc_info.value.code == "PROVIDER_OVERLOADED"
    assert exc_info.value.status_code == 503
    assert "перегружена" in exc_info.value.message.lower()


def test_gemini_provider_handles_location_blocked():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=400,
            json={
                "error": {
                    "code": 400,
                    "message": "User location is not supported for the API use.",
                }
            },
        )

    provider = GeminiLLMProvider(
        api_key="AIzaTestKey123456",
        model_name="gemini-3.8-flash",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(LLMProviderError) as exc_info:
        asyncio.run(provider.generate_xml("system", "transcript"))

    assert exc_info.value.code == "PROVIDER_REGION_BLOCKED"
    assert exc_info.value.status_code == 502
    assert "региона" in exc_info.value.message.lower()
