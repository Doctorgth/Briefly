"""Точка входа FastAPI-приложения (API + раздача собранного фронтенда из frontend/dist)."""

from __future__ import annotations

import logging
import mimetypes
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from app.api.routes import router
from app.config import Settings
from app.schemas import ErrorDetail, ErrorResponse
from app.services.database import AppDatabase
from app.services.database import AppDatabase
from app.services.history_store import HistoryStore
from app.services.llm_provider import LLMProvider, create_llm_provider
from app.services.meeting_service import MeetingService
from app.services.rate_limiter import RateLimiter
from app.services.session import SessionManager
from app.services.settings_store import UserSettingsStore
from app.services.token_counter import TokenCounter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

# На некоторых версиях Windows в реестре .js может определяться как text/plain,
# из-за чего браузер блокирует ES-модули Vite.
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/javascript", ".mjs")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")


def _register_spa_routes(app: FastAPI, dist_dir: Path) -> None:
    """Подключает безопасную раздачу собранного Vue SPA и 404 для неизвестных /api/*."""
    resolved_dist = dist_dir.resolve()

    @app.api_route(
        "/api/{missing_path:path}",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        include_in_schema=False,
    )
    async def api_not_found(missing_path: str):
        body = ErrorResponse(
            error=ErrorDetail(
                code="NOT_FOUND",
                message="Запрошенный API-эндпоинт не найден.",
            )
        )
        return JSONResponse(status_code=404, content=body.model_dump())

    @app.get("/", include_in_schema=False)
    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str = ""):
        index_file = resolved_dist / "index.html"
        if not index_file.is_file():
            body = ErrorResponse(
                error=ErrorDetail(
                    code="FRONTEND_NOT_BUILT",
                    message=(
                        "Фронтенд ещё не собран. Выполните build.bat (или build_frontend.bat) "
                        "и обновите страницу."
                    ),
                )
            )
            return JSONResponse(status_code=503, content=body.model_dump())

        if full_path:
            # Жёсткая защита от path traversal (например /../../backend/.env)
            candidate = (resolved_dist / full_path).resolve()
            if candidate.is_relative_to(resolved_dist) and candidate.is_file():
                return FileResponse(candidate)

        return FileResponse(index_file)


def create_app(
    settings: Settings | None = None,
    llm_provider: LLMProvider | None = None,
    rate_limiter: RateLimiter | None = None,
    token_counter: TokenCounter | None = None,
    history_store: HistoryStore | None = None,
    settings_store: UserSettingsStore | None = None,
    session_manager: SessionManager | None = None,
    database: AppDatabase | None = None,
    frontend_dist_dir: Path | None = None,
) -> FastAPI:
    """Фабрика приложения (удобно переопределять провайдер, БД и лимитер в тестах)."""
    resolved_settings = settings or Settings()
    limits_config = resolved_settings.resolve_limits()

    resolved_db = database or AppDatabase(resolved_settings.database_path)
    resolved_secret = (
        resolved_settings.session_secret or resolved_db.get_or_create_session_secret()
    )

    resolved_token_counter = token_counter or TokenCounter(limits_config.tokenizer_encoding)
    resolved_rate_limiter = rate_limiter or RateLimiter(limits_config, db=resolved_db)
    resolved_provider = llm_provider or create_llm_provider(resolved_settings)
    resolved_history_store = history_store or HistoryStore(
        resolved_settings.max_history_per_user,
        db=resolved_db,
    )
    resolved_settings_store = settings_store or UserSettingsStore(db=resolved_db)
    resolved_session_manager = session_manager or SessionManager(
        secret=resolved_secret,
        cookie_name=resolved_settings.cookie_name,
        cookie_secure=resolved_settings.cookie_secure,
        cookie_max_age_seconds=resolved_settings.cookie_max_age_seconds,
    )
    resolved_dist_dir = frontend_dist_dir or Path(resolved_settings.frontend_dist_dir)

    meeting_service = MeetingService(
        limits_config=limits_config,
        token_counter=resolved_token_counter,
        rate_limiter=resolved_rate_limiter,
        llm_provider=resolved_provider,
        history_store=resolved_history_store,
        settings_store=resolved_settings_store,
        default_gemini_model=resolved_settings.gemini_model,
        default_gemini_base_url=resolved_settings.gemini_base_url,
        default_openai_model=resolved_settings.openai_model,
        default_openai_base_url=resolved_settings.openai_base_url,
        timeout_seconds=resolved_settings.gemini_timeout_seconds,
        temperature=resolved_settings.llm_temperature,
        max_output_tokens=resolved_settings.llm_max_output_tokens,
    )

    app = FastAPI(
        title="Meeting Summary API",
        version="1.0.0",
        description="Сервис резюмирования встреч и выделения задач через LLM с XML-парсером.",
    )

    app.state.settings = resolved_settings
    app.state.limits_config = limits_config
    app.state.database = resolved_db
    app.state.meeting_service = meeting_service
    app.state.session_manager = resolved_session_manager
    app.state.trust_proxy_headers = resolved_settings.trust_proxy_headers
    app.state.frontend_dist_dir = resolved_dist_dir

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.resolve_cors_origins(),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        # Для Swagger (/docs, /redoc) не включаем жёсткий CSP, чтобы не ломать встроенный UI
        if request.url.path not in ("/docs", "/redoc", "/openapi.json"):
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; "
                "script-src 'self'; "
                "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                "font-src 'self' https://fonts.gstatic.com; "
                "img-src 'self' data:; "
                "connect-src 'self'; "
                "object-src 'none'; "
                "base-uri 'self'; "
                "frame-ancestors 'none'"
            )
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        body = ErrorResponse(
            error=ErrorDetail(
                code="INVALID_REQUEST",
                message="Некорректный формат запроса. Ожидается JSON с единственным строковым полем text.",
            )
        )
        return JSONResponse(status_code=422, content=body.model_dump())

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        body = ErrorResponse(
            error=ErrorDetail(
                code="INTERNAL_ERROR",
                message="Произошла внутренняя ошибка сервера. Повторите попытку позже.",
            )
        )
        return JSONResponse(status_code=500, content=body.model_dump())

    app.include_router(router)
    _register_spa_routes(app, resolved_dist_dir)
    return app


app = create_app()