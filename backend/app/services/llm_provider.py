"""Провайдеры языковых моделей: Gemini REST API и локальная mock-заглушка."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod

import httpx

from app.config import Settings
from app.prompts import build_user_prompt

logger = logging.getLogger(__name__)


class LLMProviderError(Exception):
    """Безопасная ошибка провайдера LLM, готовая для преобразования в HTTP-ответ."""

    def __init__(self, code: str, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class LLMProvider(ABC):
    """Интерфейс провайдера LLM."""

    provider_name: str
    model_name: str

    @abstractmethod
    async def generate_xml(self, system_prompt: str, transcript: str) -> str:
        """Возвращает сырой XML-ответ модели."""


class GeminiLLMProvider(LLMProvider):
    """Провайдер Google Gemini через официальный REST API."""

    provider_name = "gemini"

    def __init__(
        self,
        api_key: str,
        model_name: str,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        proxy_target: str = "",
        proxy_secret: str = "",
        timeout_seconds: float = 45.0,
        temperature: float = 0.1,
        max_output_tokens: int = 4096,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key.strip()
        self.model_name = model_name.strip()
        self._base_url = base_url.rstrip("/")
        self._proxy_target = proxy_target.strip()
        self._proxy_secret = proxy_secret.strip()
        self._timeout = timeout_seconds
        self._temperature = temperature
        self._max_output_tokens = max_output_tokens
        self._transport = transport

    def _is_placeholder_key(self) -> bool:
        lowered = self._api_key.lower()
        return (
            not self._api_key
            or "your_gemini_api_key" in lowered
            or "replace_with" in lowered
        )

    def _resolve_target_url(self) -> str:
        if self._proxy_target:
            target = self._proxy_target.rstrip("/")
            if not target.startswith(("http://", "https://")):
                target = f"http://{target}"
            if not target.endswith("/v1beta"):
                target = f"{target}/v1beta"
            return f"{target}/models/{self.model_name}:generateContent"
        return f"{self._base_url}/models/{self.model_name}:generateContent"

    async def generate_xml(self, system_prompt: str, transcript: str) -> str:
        use_proxy = bool(self._proxy_target)
        if not use_proxy and self._is_placeholder_key():
            raise LLMProviderError(
                code="API_KEY_NOT_CONFIGURED",
                message=(
                    "API-ключ Gemini не настроен на сервере. "
                    "Укажите реальный GEMINI_API_KEY или GEMINI_PROXY_TARGET в файле backend/.env."
                ),
                status_code=503,
            )

        url = self._resolve_target_url()
        headers = {
            "Content-Type": "application/json",
        }
        if use_proxy:
            # В прокси-режиме реальный ключ подставляется на стороне прокси-сервера
            if self._proxy_secret:
                headers["X-Proxy-Secret"] = self._proxy_secret
        else:
            # Ключ передаём только в заголовке, чтобы не светить его в URL и логах
            headers["x-goog-api-key"] = self._api_key
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": build_user_prompt(transcript)}],
                }
            ],
            "generationConfig": {
                "temperature": self._temperature,
                "maxOutputTokens": self._max_output_tokens,
            },
        }

        try:
            async with httpx.AsyncClient(
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                response = await client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            logger.warning("Gemini timeout for model=%s: %s", self.model_name, exc)
            raise LLMProviderError(
                code="PROVIDER_TIMEOUT",
                message="Модель не успела ответить вовремя. Попробуйте повторить запрос.",
                status_code=504,
            ) from exc
        except httpx.RequestError as exc:
            logger.warning(
                "Gemini network error for model=%s (%s): %s",
                self.model_name,
                type(exc).__name__,
                exc,
            )
            raise LLMProviderError(
                code="PROVIDER_NETWORK_ERROR",
                message="Не удалось связаться с сервером модели. Проверьте сеть/VPN и повторите попытку.",
                status_code=502,
            ) from exc

        if response.status_code >= 400:
            upstream_message = ""
            try:
                err_json = response.json()
                upstream_message = str(err_json.get("error", {}).get("message", "")).strip()
            except Exception:
                upstream_message = response.text[:300].strip()

            logger.error(
                "Gemini HTTP %s for model=%s: %s",
                response.status_code,
                self.model_name,
                upstream_message or "(empty body)",
            )

            lowered_err = upstream_message.lower()
            if response.status_code in (401, 403):
                raise LLMProviderError(
                    code="PROVIDER_AUTH_ERROR",
                    message="Провайдер модели отклонил ключ доступа. Проверьте GEMINI_API_KEY на сервере.",
                    status_code=502,
                )
            if response.status_code == 404:
                raise LLMProviderError(
                    code="PROVIDER_MODEL_NOT_FOUND",
                    message=(
                        f"Модель «{self.model_name}» не найдена в Gemini API. "
                        "Проверьте GEMINI_MODEL в backend/.env (например, gemini-2.5-flash)."
                    ),
                    status_code=502,
                )
            if response.status_code == 429:
                raise LLMProviderError(
                    code="PROVIDER_RATE_LIMITED",
                    message="Превышен лимит запросов у провайдера модели. Попробуйте немного позже.",
                    status_code=503,
                )
            if (
                response.status_code == 503
                or "high demand" in lowered_err
                or "overloaded" in lowered_err
                or "temporarily unavailable" in lowered_err
            ):
                raise LLMProviderError(
                    code="PROVIDER_OVERLOADED",
                    message=(
                        "Модель сейчас перегружена из-за высокой нагрузки. "
                        "Это временно — попробуйте повторить запрос через несколько секунд."
                    ),
                    status_code=503,
                )
            if "location is not supported" in lowered_err:
                raise LLMProviderError(
                    code="PROVIDER_REGION_BLOCKED",
                    message="Gemini API недоступен из текущего региона. Включите VPN или прокси.",
                    status_code=502,
                )
            if response.status_code in (500, 502, 504):
                raise LLMProviderError(
                    code="PROVIDER_TEMPORARY_ERROR",
                    message="Временный сбой на стороне провайдера модели. Повторите запрос чуть позже.",
                    status_code=503,
                )
            raise LLMProviderError(
                code="PROVIDER_HTTP_ERROR",
                message=(
                    f"Ошибка провайдера модели (HTTP {response.status_code}). "
                    "Подробности записаны в консоль сервера."
                ),
                status_code=502,
            )

        try:
            data = response.json()
            candidates = data.get("candidates") or []
            if not candidates:
                raise ValueError("Empty candidates")
            parts = candidates[0].get("content", {}).get("parts") or []
            text_chunks = [
                part["text"]
                for part in parts
                if isinstance(part, dict)
                and isinstance(part.get("text"), str)
                and not part.get("thought", False)
            ]
            combined = "\n".join(text_chunks).strip()
            if not combined:
                raise ValueError("Empty text content")
            return combined
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMProviderError(
                code="PROVIDER_INVALID_RESPONSE",
                message="Получен некорректный ответ от провайдера модели. Повторите попытку.",
                status_code=502,
            ) from exc


class MockLLMProvider(LLMProvider):
    """Детерминированная локальная заглушка для тестов и оффлайн-демо."""

    provider_name = "mock"
    model_name = "mock-xml-v1"

    def __init__(self, canned_xml: str | None = None) -> None:
        self._canned_xml = canned_xml

    async def generate_xml(self, system_prompt: str, transcript: str) -> str:
        if self._canned_xml is not None:
            return self._canned_xml

        lowered = transcript.lower()
        if "задач не" in lowered or "без задач" in lowered or "погод" in lowered:
            return (
                "<meeting_analysis>"
                "<summary>Участники обменялись новостями и подвели итоги, новые задачи не ставились.</summary>"
                "<participants></participants>"
                "<tasks></tasks>"
                "<agreements></agreements>"
                "</meeting_analysis>"
            )

        return (
            "<meeting_analysis>"
            "<summary>Команда договорилась выпустить первую версию в пятницу.</summary>"
            "<participants>"
            "<participant><name>Аня</name><role></role></participant>"
            "<participant><name>Борис</name><role></role></participant>"
            "</participants>"
            "<tasks>"
            "<task><title>Подготовить макет</title><assignee>Аня</assignee><deadline></deadline></task>"
            "<task><title>Проверить форму</title><assignee>Борис</assignee><deadline></deadline></task>"
            "</tasks>"
            "<agreements>"
            "<agreement>Выпустить первую версию в пятницу</agreement>"
            "</agreements>"
            "</meeting_analysis>"
        )


class OpenAICompatibleLLMProvider(LLMProvider):
    """Провайдер для OpenAI-совместимых API (OpenAI, DeepSeek, Ollama, vLLM и др.)."""

    provider_name = "openai"

    def __init__(
        self,
        api_key: str,
        model_name: str,
        base_url: str = "https://api.openai.com/v1",
        proxy_target: str = "",
        proxy_secret: str = "",
        timeout_seconds: float = 45.0,
        temperature: float = 0.1,
        max_output_tokens: int = 4096,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key.strip()
        self.model_name = (model_name or "gpt-4o-mini").strip()
        self._base_url = (base_url or "https://api.openai.com/v1").strip().rstrip("/")
        self._proxy_target = proxy_target.strip()
        self._proxy_secret = proxy_secret.strip()
        self._timeout = timeout_seconds
        self._temperature = temperature
        self._max_output_tokens = max_output_tokens
        self._transport = transport

    def _resolve_target_url(self) -> str:
        raw = self._proxy_target or self._base_url
        target = raw.rstrip("/")
        if not target.startswith(("http://", "https://")):
            target = f"http://{target}"
        if target.endswith("/chat/completions"):
            return target
        return f"{target}/chat/completions"

    async def generate_xml(self, system_prompt: str, transcript: str) -> str:
        use_proxy = bool(self._proxy_target)
        if not use_proxy and not self._api_key:
            raise LLMProviderError(
                code="API_KEY_NOT_CONFIGURED",
                message="API-ключ не настроен. Укажите ключ в настройках или в backend/.env.",
                status_code=503,
            )

        url = self._resolve_target_url()
        headers = {"Content-Type": "application/json"}
        if use_proxy and self._proxy_secret:
            headers["X-Proxy-Secret"] = self._proxy_secret
        if self._api_key and not use_proxy:
            headers["Authorization"] = f"Bearer {self._api_key}"

        payload = {
            "model": self.model_name,
            "temperature": self._temperature,
            "max_tokens": self._max_output_tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": build_user_prompt(transcript)},
            ],
        }

        try:
            async with httpx.AsyncClient(
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                response = await client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            logger.warning("OpenAI-compatible timeout for model=%s: %s", self.model_name, exc)
            raise LLMProviderError(
                code="PROVIDER_TIMEOUT",
                message="Модель не успела ответить вовремя. Попробуйте повторить запрос.",
                status_code=504,
            ) from exc
        except httpx.RequestError as exc:
            logger.warning(
                "OpenAI-compatible network error for model=%s (%s): %s",
                self.model_name,
                type(exc).__name__,
                exc,
            )
            raise LLMProviderError(
                code="PROVIDER_NETWORK_ERROR",
                message="Не удалось связаться с сервером модели. Проверьте URL, сеть и повторите попытку.",
                status_code=502,
            ) from exc

        if response.status_code >= 400:
            upstream_message = ""
            try:
                err_json = response.json()
                upstream_message = str(err_json.get("error", {}).get("message", "")).strip()
            except Exception:
                upstream_message = response.text[:300].strip()

            logger.error(
                "OpenAI-compatible HTTP %s for model=%s: %s",
                response.status_code,
                self.model_name,
                upstream_message or "(empty body)",
            )
            if response.status_code in (401, 403):
                raise LLMProviderError(
                    code="PROVIDER_AUTH_ERROR",
                    message="Провайдер отклонил API-ключ. Проверьте ключ в настройках.",
                    status_code=502,
                )
            if response.status_code == 404:
                raise LLMProviderError(
                    code="PROVIDER_MODEL_NOT_FOUND",
                    message=f"Модель или URL «{self.model_name}» не найдены у провайдера.",
                    status_code=502,
                )
            if response.status_code == 429:
                raise LLMProviderError(
                    code="PROVIDER_RATE_LIMITED",
                    message="Превышен лимит запросов у провайдера модели.",
                    status_code=503,
                )
            if response.status_code == 503:
                raise LLMProviderError(
                    code="PROVIDER_OVERLOADED",
                    message="Модель временно перегружена. Повторите запрос чуть позже.",
                    status_code=503,
                )
            raise LLMProviderError(
                code="PROVIDER_HTTP_ERROR",
                message=f"Ошибка провайдера модели (HTTP {response.status_code}).",
                status_code=502,
            )

        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("Empty content")
            return content.strip()
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMProviderError(
                code="PROVIDER_INVALID_RESPONSE",
                message="Получен некорректный ответ от провайдера модели.",
                status_code=502,
            ) from exc


def create_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "mock":
        return MockLLMProvider()
    if settings.llm_provider == "openai":
        return OpenAICompatibleLLMProvider(
            api_key=settings.openai_api_key,
            model_name=settings.openai_model,
            base_url=settings.openai_base_url,
            proxy_target=settings.gemini_proxy_target,
            proxy_secret=settings.gemini_proxy_secret,
            timeout_seconds=settings.gemini_timeout_seconds,
            temperature=settings.llm_temperature,
            max_output_tokens=settings.llm_max_output_tokens,
        )
    return GeminiLLMProvider(
        api_key=settings.gemini_api_key,
        model_name=settings.gemini_model,
        base_url=settings.gemini_base_url,
        proxy_target=settings.gemini_proxy_target,
        proxy_secret=settings.gemini_proxy_secret,
        timeout_seconds=settings.gemini_timeout_seconds,
        temperature=settings.llm_temperature,
        max_output_tokens=settings.llm_max_output_tokens,
    )
