"""Оркестрация обработки встречи: валидация, токены, лимиты (с откатом при ошибке), LLM, XML и история."""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone

from app.config import LimitsConfig
from app.prompts import SYSTEM_PROMPT
from app.schemas import (
    ActiveJobSnapshot,
    LimitsSnapshot,
    SummarizeResponse,
    TokenCountResponse,
)
from app.services.history_store import HistoryStore
from app.services.llm_provider import (
    GeminiLLMProvider,
    LLMProvider,
    LLMProviderError,
    OpenAICompatibleLLMProvider,
)
from app.services.rate_limiter import RateLimiter
from app.services.settings_store import StoredUserSettings, UserSettingsStore
from app.services.token_counter import TokenCounter
from app.services.xml_parser import XMLParseError, parse_meeting_xml


class MeetingServiceError(Exception):
    """Доменная ошибка, отображаемая на конкретный HTTP-статус и JSON ErrorResponse."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int,
        limits: LimitsSnapshot | None = None,
        retry_after_seconds: int | None = None,
        input_tokens: int | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.limits = limits
        self.retry_after_seconds = retry_after_seconds
        self.input_tokens = input_tokens


class MeetingService:
    """Связывает счётчик токенов, rate-limiter, провайдер LLM, XML-парсер и историю."""

    def __init__(
        self,
        limits_config: LimitsConfig,
        token_counter: TokenCounter,
        rate_limiter: RateLimiter,
        llm_provider: LLMProvider,
        history_store: HistoryStore | None = None,
        settings_store: UserSettingsStore | None = None,
        default_gemini_model: str = "gemini-3.5-flash-lite",
        default_gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        default_openai_model: str = "gpt-4o-mini",
        default_openai_base_url: str = "https://api.openai.com/v1",
        timeout_seconds: float = 45.0,
        temperature: float = 0.1,
        max_output_tokens: int = 4096,
    ) -> None:
        self.limits_config = limits_config
        self.token_counter = token_counter
        self.rate_limiter = rate_limiter
        self.llm_provider = llm_provider
        self.history_store = history_store or HistoryStore()
        self.settings_store = settings_store or UserSettingsStore()
        self._default_gemini_model = default_gemini_model
        self._default_gemini_base_url = default_gemini_base_url
        self._default_openai_model = default_openai_model
        self._default_openai_base_url = default_openai_base_url
        self._timeout_seconds = timeout_seconds
        self._temperature = temperature
        self._max_output_tokens = max_output_tokens
        self._jobs_lock = threading.Lock()
        self._active_jobs: dict[str, dict[str, ActiveJobSnapshot]] = {}

    def _is_using_custom_key(self, user_settings: StoredUserSettings | None) -> bool:
        if user_settings is None:
            return False
        # Считаем режим персональным, если пользователь указал свой ключ или свой прокси-сервер
        return user_settings.has_custom_api_key or bool(user_settings.proxy_target)

    def _resolve_provider(
        self,
        user_settings: StoredUserSettings | None,
    ) -> tuple[LLMProvider, bool]:
        if not self._is_using_custom_key(user_settings):
            return self.llm_provider, False

        assert user_settings is not None
        if user_settings.provider == "openai":
            return (
                OpenAICompatibleLLMProvider(
                    api_key=user_settings.api_key or "",
                    model_name=user_settings.model or self._default_openai_model,
                    base_url=user_settings.base_url or self._default_openai_base_url,
                    proxy_target=user_settings.proxy_target or "",
                    timeout_seconds=self._timeout_seconds,
                    temperature=self._temperature,
                    max_output_tokens=self._max_output_tokens,
                ),
                True,
            )

        return (
            GeminiLLMProvider(
                api_key=user_settings.api_key or "",
                model_name=user_settings.model or self._default_gemini_model,
                base_url=user_settings.base_url or self._default_gemini_base_url,
                proxy_target=user_settings.proxy_target or "",
                timeout_seconds=self._timeout_seconds,
                temperature=self._temperature,
                max_output_tokens=self._max_output_tokens,
            ),
            True,
        )

    def _register_active_job(self, user_id: str, text: str, input_tokens: int) -> ActiveJobSnapshot:
        job = ActiveJobSnapshot(
            id=uuid.uuid4().hex,
            started_at=datetime.now(timezone.utc).isoformat(),
            text=text,
            input_tokens=input_tokens,
        )
        with self._jobs_lock:
            self._active_jobs.setdefault(user_id, {})[job.id] = job
        return job

    def _finish_active_job(self, user_id: str, job_id: str) -> None:
        with self._jobs_lock:
            user_jobs = self._active_jobs.get(user_id)
            if not user_jobs:
                return
            user_jobs.pop(job_id, None)
            if not user_jobs:
                self._active_jobs.pop(user_id, None)

    def _get_active_job(self, user_id: str) -> ActiveJobSnapshot | None:
        with self._jobs_lock:
            user_jobs = self._active_jobs.get(user_id)
            if not user_jobs:
                return None
            # Возвращаем самый свежий активный запрос
            return list(user_jobs.values())[-1]

    def count_tokens(self, text: str) -> TokenCountResponse:
        if len(text) > self.limits_config.max_raw_body_chars:
            raise MeetingServiceError(
                code="PAYLOAD_TOO_LARGE",
                message=(
                    f"Текст слишком большой. Допустимый максимум — "
                    f"{self.limits_config.max_tokens_per_request} токенов."
                ),
                status_code=413,
            )
        result = self.token_counter.count(text)
        return TokenCountResponse(
            tokens=result.tokens,
            max_tokens_per_request=self.limits_config.max_tokens_per_request,
            exceeded=result.tokens > self.limits_config.max_tokens_per_request,
            encoding=result.encoding,
            method=result.method,
        )

    def get_limits(self, user_id: str) -> LimitsSnapshot:
        user_settings = self.settings_store.get(user_id)
        using_custom = self._is_using_custom_key(user_settings)
        snapshot = self.rate_limiter.get_snapshot(user_id)
        return snapshot.model_copy(
            update={
                "active_job": self._get_active_job(user_id),
                "using_custom_key": using_custom,
            }
        )

    async def summarize(self, text: str, client_id: str) -> SummarizeResponse:
        cleaned = text.strip()
        if not cleaned:
            raise MeetingServiceError(
                code="EMPTY_TEXT",
                message="Введите текст расшифровки встречи перед отправкой.",
                status_code=400,
                limits=self.rate_limiter.get_snapshot(client_id),
            )

        # Защита от DoS огромным телом запроса ещё до запуска токенизатора
        if len(cleaned) > self.limits_config.max_raw_body_chars:
            msg = (
                f"Текст превышает допустимый лимит {self.limits_config.max_tokens_per_request} "
                "токенов на один запрос. Сократите текст и попробуйте снова."
            )
            self.history_store.add_error(
                client_id,
                text=cleaned[:2000],
                error_code="TOKEN_LIMIT_EXCEEDED",
                error_message=msg,
            )
            raise MeetingServiceError(
                code="TOKEN_LIMIT_EXCEEDED",
                message=msg,
                status_code=413,
                limits=self.rate_limiter.get_snapshot(client_id),
            )

        # 1. Точный подсчёт токенов через OpenAI tiktoken
        token_result = self.token_counter.count(cleaned)
        if token_result.tokens > self.limits_config.max_tokens_per_request:
            msg = (
                f"Текст содержит {token_result.tokens} токенов — это больше лимита "
                f"{self.limits_config.max_tokens_per_request} на один запрос."
            )
            self.history_store.add_error(
                client_id,
                text=cleaned,
                error_code="TOKEN_LIMIT_EXCEEDED",
                error_message=msg,
                input_tokens=token_result.tokens,
            )
            raise MeetingServiceError(
                code="TOKEN_LIMIT_EXCEEDED",
                message=msg,
                status_code=413,
                limits=self.rate_limiter.get_snapshot(client_id),
                input_tokens=token_result.tokens,
            )

        # 2. Выбираем провайдер: персональный ключ пользователя (без лимитов) или демо-режим
        user_settings = self.settings_store.get(client_id)
        active_provider, using_custom_key = self._resolve_provider(user_settings)
        reservation = None

        if using_custom_key:
            current_limits = self.rate_limiter.get_snapshot(client_id).model_copy(
                update={"using_custom_key": True}
            )
        else:
            decision = self.rate_limiter.reserve(client_id)
            if not decision.allowed:
                if decision.limit_type == "hour":
                    msg = (
                        f"Превышен ваш часовой лимит запросов "
                        f"({self.limits_config.max_requests_per_hour} в час). "
                        f"Повторите попытку через {decision.retry_after_seconds} сек."
                    )
                    code = "HOURLY_RATE_LIMIT_EXCEEDED"
                else:
                    msg = (
                        f"Превышен общий дневной лимит сервиса "
                        f"({self.limits_config.max_requests_per_day} в день на всех пользователей). "
                        f"Повторите попытку через {decision.retry_after_seconds} сек."
                    )
                    code = "DAILY_RATE_LIMIT_EXCEEDED"

                self.history_store.add_error(
                    client_id,
                    text=cleaned,
                    error_code=code,
                    error_message=msg,
                    input_tokens=token_result.tokens,
                )
                raise MeetingServiceError(
                    code=code,
                    message=msg,
                    status_code=429,
                    limits=decision.snapshot,
                    retry_after_seconds=decision.retry_after_seconds,
                )
            reservation = decision.reservation
            current_limits = decision.snapshot

        # Регистрируем активный запрос, чтобы после F5 фронт знал, что обработка всё ещё идёт
        active_job = self._register_active_job(client_id, cleaned, token_result.tokens)
        try:
            # 3. Запрос к языковой модели — при ошибке возвращаем забронированный слот!
            try:
                raw_xml = await active_provider.generate_xml(SYSTEM_PROMPT, cleaned)
            except LLMProviderError as exc:
                restored_limits = (
                    self.rate_limiter.rollback(reservation)
                    if reservation is not None
                    else current_limits
                )
                self.history_store.add_error(
                    client_id,
                    text=cleaned,
                    error_code=exc.code,
                    error_message=exc.message,
                    input_tokens=token_result.tokens,
                )
                raise MeetingServiceError(
                    code=exc.code,
                    message=exc.message,
                    status_code=exc.status_code,
                    limits=restored_limits,
                ) from exc
            except Exception as exc:
                restored_limits = (
                    self.rate_limiter.rollback(reservation)
                    if reservation is not None
                    else current_limits
                )
                msg = "Произошла непредвиденная ошибка при обращении к модели. Повторите попытку."
                self.history_store.add_error(
                    client_id,
                    text=cleaned,
                    error_code="PROVIDER_UNEXPECTED_ERROR",
                    error_message=msg,
                    input_tokens=token_result.tokens,
                )
                raise MeetingServiceError(
                    code="PROVIDER_UNEXPECTED_ERROR",
                    message=msg,
                    status_code=502,
                    limits=restored_limits,
                ) from exc

            # 4. Безопасный парсинг XML-ответа — при ошибке также возвращаем слот!
            try:
                analysis = parse_meeting_xml(raw_xml)
            except XMLParseError as exc:
                restored_limits = (
                    self.rate_limiter.rollback(reservation)
                    if reservation is not None
                    else current_limits
                )
                msg = (
                    "Модель вернула ответ в некорректном формате. "
                    "Лимит не списан, текст сохранён — попробуйте повторить запрос."
                )
                self.history_store.add_error(
                    client_id,
                    text=cleaned,
                    error_code="INVALID_MODEL_RESPONSE",
                    error_message=msg,
                    input_tokens=token_result.tokens,
                )
                raise MeetingServiceError(
                    code="INVALID_MODEL_RESPONSE",
                    message=msg,
                    status_code=502,
                    limits=restored_limits,
                ) from exc

            # Успех — лимит остаётся засчитанным (для демо-режима), сохраняем в историю пользователя
            self.history_store.add_success(
                client_id,
                text=cleaned,
                analysis=analysis,
                input_tokens=token_result.tokens,
                provider=active_provider.provider_name,
                model=active_provider.model_name,
            )

            return SummarizeResponse(
                analysis=analysis,
                input_tokens=token_result.tokens,
                provider=active_provider.provider_name,
                model=active_provider.model_name,
                limits=current_limits,
            )
        finally:
            self._finish_active_job(client_id, active_job.id)