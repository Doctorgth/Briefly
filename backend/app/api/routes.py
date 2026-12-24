"""HTTP-эндпоинты приложения с cookie-идентификацией пользователей и историей."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse

from app.schemas import (
    DeleteHistoryResponse,
    ErrorDetail,
    ErrorResponse,
    HistoryListResponse,
    LimitsSnapshot,
    SummarizeRequest,
    SummarizeResponse,
    TokenCountRequest,
    TokenCountResponse,
    UserSettingsResponse,
    UserSettingsUpdateRequest,
)
from app.services.meeting_service import MeetingService, MeetingServiceError
from app.services.session import SessionManager
from app.services.settings_store import StoredUserSettings, mask_api_key

router = APIRouter(prefix="/api", tags=["meetings"])


def _resolve_user(request: Request) -> tuple[str, bool, SessionManager]:
    session_manager: SessionManager = request.app.state.session_manager
    user_id, is_new = session_manager.resolve_user(request)
    return user_id, is_new, session_manager


def _error_json(
    exc: MeetingServiceError,
    session_manager: SessionManager | None = None,
    user_id: str | None = None,
    is_new: bool = False,
) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorDetail(
            code=exc.code,
            message=exc.message,
            limits=exc.limits,
            retry_after_seconds=exc.retry_after_seconds,
            input_tokens=exc.input_tokens,
        )
    )
    headers: dict[str, str] = {}
    if exc.retry_after_seconds is not None and exc.status_code == 429:
        headers["Retry-After"] = str(exc.retry_after_seconds)
    response = JSONResponse(
        status_code=exc.status_code,
        content=body.model_dump(),
        headers=headers,
    )
    if is_new and session_manager is not None and user_id is not None:
        session_manager.attach_cookie(response, user_id)
    return response


@router.get("/health")
async def health_check(request: Request) -> dict[str, str]:
    service: MeetingService = request.app.state.meeting_service
    return {
        "status": "ok",
        "provider": service.llm_provider.provider_name,
        "model": service.llm_provider.model_name,
    }


@router.get("/limits", response_model=LimitsSnapshot)
async def get_limits(request: Request, response: Response) -> LimitsSnapshot:
    service: MeetingService = request.app.state.meeting_service
    user_id, is_new, session_manager = _resolve_user(request)
    if is_new:
        session_manager.attach_cookie(response, user_id)
    return service.get_limits(user_id)


@router.get("/history", response_model=HistoryListResponse)
async def get_history(request: Request, response: Response) -> HistoryListResponse:
    service: MeetingService = request.app.state.meeting_service
    user_id, is_new, session_manager = _resolve_user(request)
    if is_new:
        session_manager.attach_cookie(response, user_id)
    return HistoryListResponse(items=service.history_store.list_items(user_id))


@router.delete(
    "/history/{item_id}",
    response_model=DeleteHistoryResponse,
    responses={404: {"model": ErrorResponse}},
)
async def delete_history_item(request: Request, response: Response, item_id: str):
    service: MeetingService = request.app.state.meeting_service
    user_id, is_new, session_manager = _resolve_user(request)
    deleted, remaining = service.history_store.delete_item(user_id, item_id)
    if not deleted:
        return _error_json(
            MeetingServiceError(
                code="HISTORY_ITEM_NOT_FOUND",
                message="Запись истории не найдена.",
                status_code=404,
            ),
            session_manager=session_manager,
            user_id=user_id,
            is_new=is_new,
        )
    if is_new:
        session_manager.attach_cookie(response, user_id)
    return DeleteHistoryResponse(deleted=True, remaining_count=remaining)


@router.delete("/history", response_model=DeleteHistoryResponse)
async def clear_history(request: Request, response: Response) -> DeleteHistoryResponse:
    service: MeetingService = request.app.state.meeting_service
    user_id, is_new, session_manager = _resolve_user(request)
    service.history_store.clear_user(user_id)
    if is_new:
        session_manager.attach_cookie(response, user_id)
    return DeleteHistoryResponse(deleted=True, remaining_count=0)


def _to_settings_response(
    service: MeetingService,
    stored: StoredUserSettings | None,
) -> UserSettingsResponse:
    demo_provider = service.llm_provider.provider_name
    demo_model = service.llm_provider.model_name
    if stored is None:
        return UserSettingsResponse(
            provider="gemini",
            has_custom_api_key=False,
            api_key_masked=None,
            model=None,
            base_url=None,
            proxy_target=None,
            using_custom_key=False,
            demo_provider=demo_provider,
            demo_model=demo_model,
        )
    using_custom = stored.has_custom_api_key or bool(stored.proxy_target)
    return UserSettingsResponse(
        provider=stored.provider,
        has_custom_api_key=stored.has_custom_api_key,
        api_key_masked=mask_api_key(stored.api_key),
        model=stored.model,
        base_url=stored.base_url,
        proxy_target=stored.proxy_target,
        using_custom_key=using_custom,
        demo_provider=demo_provider,
        demo_model=demo_model,
    )


_HOST_PORT_RE = re.compile(r"^[A-Za-z0-9.-]+(?::\d{1,5})?$")


def _validate_optional_url(
    raw: str | None,
    field_label: str,
    *,
    allow_bare_host_port: bool = False,
) -> None:
    if not raw or not raw.strip():
        return
    cleaned = raw.strip()
    if any(ch.isspace() for ch in cleaned):
        raise MeetingServiceError(
            code="INVALID_URL",
            message=f"Поле «{field_label}» не должно содержать пробелы.",
            status_code=400,
        )

    if allow_bare_host_port and "://" not in cleaned and _HOST_PORT_RE.match(cleaned):
        return

    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise MeetingServiceError(
            code="INVALID_URL",
            message=(
                f"Поле «{field_label}» должно быть корректным адресом http:// или https://"
                + (" (либо host:port)." if allow_bare_host_port else ".")
            ),
            status_code=400,
        )


@router.get("/settings", response_model=UserSettingsResponse)
async def get_user_settings(request: Request, response: Response) -> UserSettingsResponse:
    service: MeetingService = request.app.state.meeting_service
    user_id, is_new, session_manager = _resolve_user(request)
    if is_new:
        session_manager.attach_cookie(response, user_id)
    return _to_settings_response(service, service.settings_store.get(user_id))


@router.put("/settings", response_model=UserSettingsResponse)
async def update_user_settings(
    request: Request,
    response: Response,
    payload: UserSettingsUpdateRequest,
):
    service: MeetingService = request.app.state.meeting_service
    user_id, is_new, session_manager = _resolve_user(request)
    try:
        _validate_optional_url(payload.base_url, "URL провайдера", allow_bare_host_port=False)
        _validate_optional_url(
            payload.proxy_target,
            "Target IP / Прокси",
            allow_bare_host_port=True,
        )
    except MeetingServiceError as exc:
        return _error_json(exc, session_manager=session_manager, user_id=user_id, is_new=is_new)

    stored = service.settings_store.upsert(
        user_id,
        provider=payload.provider,
        api_key=payload.api_key,
        model=payload.model,
        base_url=payload.base_url,
        proxy_target=payload.proxy_target,
    )
    if is_new:
        session_manager.attach_cookie(response, user_id)
    return _to_settings_response(service, stored)


@router.delete("/settings", response_model=UserSettingsResponse)
async def delete_user_settings(request: Request, response: Response) -> UserSettingsResponse:
    service: MeetingService = request.app.state.meeting_service
    user_id, is_new, session_manager = _resolve_user(request)
    service.settings_store.delete(user_id)
    if is_new:
        session_manager.attach_cookie(response, user_id)
    return _to_settings_response(service, None)


@router.post("/tokens", response_model=TokenCountResponse, responses={413: {"model": ErrorResponse}})
async def count_tokens(request: Request, payload: TokenCountRequest):
    service: MeetingService = request.app.state.meeting_service
    try:
        return service.count_tokens(payload.text)
    except MeetingServiceError as exc:
        return _error_json(exc)


@router.post(
    "/summarize",
    response_model=SummarizeResponse,
    responses={
        400: {"model": ErrorResponse},
        413: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
        504: {"model": ErrorResponse},
    },
)
async def summarize_meeting(request: Request, response: Response, payload: SummarizeRequest):
    service: MeetingService = request.app.state.meeting_service
    user_id, is_new, session_manager = _resolve_user(request)
    try:
        result = await service.summarize(payload.text, client_id=user_id)
        if is_new:
            session_manager.attach_cookie(response, user_id)
        return result
    except MeetingServiceError as exc:
        return _error_json(exc, session_manager=session_manager, user_id=user_id, is_new=is_new)