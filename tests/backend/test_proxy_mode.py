"""Тесты работы GeminiLLMProvider через внешний прокси (GEMINI_PROXY_TARGET)."""

import asyncio

import httpx
import pytest

from app.services.llm_provider import GeminiLLMProvider, LLMProviderError


def _ok_gemini_response() -> httpx.Response:
    return httpx.Response(
        status_code=200,
        json={
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": (
                                    "<meeting_analysis>"
                                    "<summary>Ответ через прокси.</summary>"
                                    "<tasks></tasks>"
                                    "</meeting_analysis>"
                                )
                            }
                        ]
                    }
                }
            ]
        },
    )


def test_proxy_mode_works_without_local_api_key_and_sends_proxy_secret():
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["headers"] = dict(request.headers)
        return _ok_gemini_response()

    provider = GeminiLLMProvider(
        api_key="",  # Ключа на бэкенде нет — подменяет прокси
        model_name="gemini-2.5-flash",
        proxy_target="123.45.67.89:8080",
        proxy_secret="my-shared-secret",
        transport=httpx.MockTransport(handler),
    )

    xml = asyncio.run(provider.generate_xml("system", "transcript"))
    assert "Ответ через прокси." in xml
    assert captured["url"] == "http://123.45.67.89:8080/v1beta/models/gemini-2.5-flash:generateContent"
    headers = captured["headers"]
    assert isinstance(headers, dict)
    assert headers.get("x-proxy-secret") == "my-shared-secret"
    assert "x-goog-api-key" not in headers


def test_proxy_mode_does_not_duplicate_v1beta_suffix():
    captured_url = ""

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal captured_url
        captured_url = str(request.url)
        return _ok_gemini_response()

    provider = GeminiLLMProvider(
        api_key="",
        model_name="gemini-2.5-flash",
        proxy_target="https://proxy.example.com/v1beta/",
        transport=httpx.MockTransport(handler),
    )

    asyncio.run(provider.generate_xml("system", "transcript"))
    assert captured_url == "https://proxy.example.com/v1beta/models/gemini-2.5-flash:generateContent"


def test_direct_mode_still_requires_api_key():
    provider = GeminiLLMProvider(
        api_key="",
        model_name="gemini-2.5-flash",
        proxy_target="",
    )

    with pytest.raises(LLMProviderError) as exc_info:
        asyncio.run(provider.generate_xml("system", "transcript"))

    assert exc_info.value.code == "API_KEY_NOT_CONFIGURED"
    assert exc_info.value.status_code == 503
