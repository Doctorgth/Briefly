"""Конфигурация приложения и лимитов с загрузкой из .env и limits.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent
DEFAULT_LIMITS_FILE = BACKEND_DIR / "limits.json"
DEFAULT_FRONTEND_DIST_DIR = ROOT_DIR / "frontend" / "dist"


class LimitsConfig(BaseModel):
    """Настраиваемые лимиты использования сервиса."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    max_tokens_per_request: int = Field(default=30000, ge=1, le=500000)
    max_requests_per_hour: int = Field(default=20, ge=1, le=10000)
    max_requests_per_day: int = Field(default=60, ge=1, le=100000)
    tokenizer_encoding: str = Field(default="cl100k_base", min_length=1)

    @property
    def max_raw_body_chars(self) -> int:
        """Жёсткий предохранитель от гигантских payload ещё до токенизации."""
        return max(self.max_tokens_per_request * 8, 1024)


def load_limits_from_file(path: Path = DEFAULT_LIMITS_FILE) -> LimitsConfig:
    """Читает базовые лимиты из JSON-конфига."""
    if not path.exists():
        return LimitsConfig()
    raw = json.loads(path.read_text(encoding="utf-8"))
    return LimitsConfig.model_validate(raw)


class Settings(BaseSettings):
    """Переменные окружения приложения."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    llm_provider: Literal["gemini", "openai", "mock"] = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    # Если задан — запросы уходят на ваш прокси (подмена ключа выполняется на стороне прокси)
    gemini_proxy_target: str = ""
    gemini_proxy_secret: str = ""
    gemini_timeout_seconds: float = Field(default=45.0, gt=0, le=180)

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = "https://api.openai.com/v1"
    llm_temperature: float = Field(default=0.1, ge=0.0, le=1.0)
    llm_max_output_tokens: int = Field(default=4096, ge=256, le=16384)

    limits_file_path: str = str(DEFAULT_LIMITS_FILE)
    max_tokens_per_request: int | None = Field(default=None, ge=1, le=500000)
    max_requests_per_hour: int | None = Field(default=None, ge=1, le=10000)
    max_requests_per_day: int | None = Field(default=None, ge=1, le=100000)
    tokenizer_encoding: str | None = None

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000"
    trust_proxy_headers: bool = False
    frontend_dist_dir: str = str(DEFAULT_FRONTEND_DIST_DIR)
    session_secret: str = ""
    cookie_secure: bool = False
    cookie_name: str = "briefly_uid"
    cookie_max_age_seconds: int = 60 * 60 * 24 * 30
    max_history_per_user: int = Field(default=100, ge=1, le=1000)
    database_path: str = str(BACKEND_DIR / "data" / "briefly.db")
    database_path: str = str(BACKEND_DIR / "data" / "briefly.db")

    def resolve_limits(self) -> LimitsConfig:
        """Объединяет limits.json и переопределения из переменных окружения."""
        file_limits = load_limits_from_file(Path(self.limits_file_path))
        merged = {
            "max_tokens_per_request": (
                self.max_tokens_per_request
                if self.max_tokens_per_request is not None
                else file_limits.max_tokens_per_request
            ),
            "max_requests_per_hour": (
                self.max_requests_per_hour
                if self.max_requests_per_hour is not None
                else file_limits.max_requests_per_hour
            ),
            "max_requests_per_day": (
                self.max_requests_per_day
                if self.max_requests_per_day is not None
                else file_limits.max_requests_per_day
            ),
            "tokenizer_encoding": self.tokenizer_encoding or file_limits.tokenizer_encoding,
        }
        return LimitsConfig.model_validate(merged)

    def resolve_cors_origins(self) -> list[str]:
        """Превращает строку CORS_ORIGINS в очищенный список."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
