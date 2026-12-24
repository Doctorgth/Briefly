"""Pydantic-схемы запросов, ответов и ошибок API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SummarizeRequest(BaseModel):
    """Запрос на анализ встречи. Запрещаем любые лишние поля (защита от подмены конфига)."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., description="Текстовая расшифровка встречи")


class TokenCountRequest(BaseModel):
    """Запрос на точный подсчёт токенов через OpenAI tiktoken."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(default="")


class ParticipantItem(BaseModel):
    name: str
    role: str | None = None


class TaskItem(BaseModel):
    title: str
    assignee: str | None = None
    deadline: str | None = None


class MeetingAnalysis(BaseModel):
    summary: str
    participants: list[ParticipantItem] = Field(default_factory=list)
    tasks: list[TaskItem] = Field(default_factory=list)
    agreements: list[str] = Field(default_factory=list)


class ActiveJobSnapshot(BaseModel):
    id: str
    started_at: str
    text: str
    input_tokens: int


class LimitsSnapshot(BaseModel):
    max_tokens_per_request: int
    max_requests_per_hour: int
    max_requests_per_day: int
    used_this_hour: int
    used_today: int
    remaining_this_hour: int
    remaining_today: int
    reset_hour_seconds: int = 0
    reset_day_seconds: int = 0
    tokenizer_encoding: str
    is_daily_global: bool = True
    using_custom_key: bool = False
    active_job: ActiveJobSnapshot | None = None


class UserSettingsUpdateRequest(BaseModel):
    """Персональные настройки провайдера/ключа пользователя."""

    model_config = ConfigDict(extra="forbid")

    provider: Literal["gemini", "openai"] = "gemini"
    # Пустая строка = оставить ранее сохранённый ключ без изменений; None = не менять
    api_key: str | None = Field(default=None, max_length=512)
    model: str | None = Field(default=None, max_length=128)
    base_url: str | None = Field(default=None, max_length=512)
    proxy_target: str | None = Field(default=None, max_length=512)


class UserSettingsResponse(BaseModel):
    provider: Literal["gemini", "openai"]
    has_custom_api_key: bool
    api_key_masked: str | None = None
    model: str | None = None
    base_url: str | None = None
    proxy_target: str | None = None
    using_custom_key: bool
    demo_provider: str
    demo_model: str


class HistoryItem(BaseModel):
    id: str
    created_at: str
    text: str
    status: Literal["success", "error"]
    error_code: str | None = None
    error_message: str | None = None
    analysis: MeetingAnalysis | None = None
    input_tokens: int | None = None
    provider: str | None = None
    model: str | None = None


class HistoryListResponse(BaseModel):
    items: list[HistoryItem] = Field(default_factory=list)


class DeleteHistoryResponse(BaseModel):
    deleted: bool
    remaining_count: int


class TokenCountResponse(BaseModel):
    tokens: int
    max_tokens_per_request: int
    exceeded: bool
    encoding: str
    method: Literal["tiktoken", "fallback"]


class SummarizeResponse(BaseModel):
    analysis: MeetingAnalysis
    input_tokens: int
    provider: str
    model: str
    limits: LimitsSnapshot


class ErrorDetail(BaseModel):
    code: str
    message: str
    limits: LimitsSnapshot | None = None
    retry_after_seconds: int | None = None
    input_tokens: int | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail
