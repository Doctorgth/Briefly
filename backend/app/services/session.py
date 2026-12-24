"""Подписанная cookie-идентификация пользователей (HttpOnly, SameSite=Lax)."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets

from fastapi import Request, Response

_UID_RE = re.compile(r"^[0-9a-f]{32}$")
_SIG_RE = re.compile(r"^[0-9a-f]{64}$")


class SessionManager:
    """Выдаёт и проверяет подписанный идентификатор пользователя в cookie."""

    def __init__(
        self,
        secret: str = "",
        cookie_name: str = "briefly_uid",
        cookie_secure: bool = False,
        cookie_max_age_seconds: int = 60 * 60 * 24 * 30,
    ) -> None:
        self._secret = (secret or secrets.token_hex(32)).encode("utf-8")
        self.cookie_name = cookie_name
        self.cookie_secure = cookie_secure
        self.cookie_max_age_seconds = cookie_max_age_seconds

    def _sign(self, uid: str) -> str:
        return hmac.new(self._secret, uid.encode("ascii"), hashlib.sha256).hexdigest()

    def _encode_cookie(self, uid: str) -> str:
        return f"{uid}.{self._sign(uid)}"

    def _verify_cookie(self, raw: str | None) -> str | None:
        if not raw or "." not in raw or len(raw) > 120:
            return None
        parts = raw.split(".", 1)
        if len(parts) != 2:
            return None
        uid, sig = parts
        if not _UID_RE.match(uid) or not _SIG_RE.match(sig):
            return None
        expected = self._sign(uid)
        if not hmac.compare_digest(sig, expected):
            return None
        return uid

    def resolve_user(self, request: Request) -> tuple[str, bool]:
        """Возвращает (user_id, is_new)."""
        raw_cookie = request.cookies.get(self.cookie_name)
        verified_uid = self._verify_cookie(raw_cookie)
        if verified_uid is not None:
            return verified_uid, False
        return secrets.token_hex(16), True

    def attach_cookie(self, response: Response, user_id: str) -> None:
        response.set_cookie(
            key=self.cookie_name,
            value=self._encode_cookie(user_id),
            max_age=self.cookie_max_age_seconds,
            httponly=True,
            samesite="lax",
            secure=self.cookie_secure,
            path="/",
        )
