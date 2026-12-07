"""Xác thực: chế độ dev (một người dùng cấu hình) hoặc OAuth GitLab với cookie ký HMAC."""

from __future__ import annotations

import base64
import hashlib
import hmac
import time
from urllib.parse import urlsplit

from fastapi import Request

from ..settings import Settings
from .problems import Problem

COOKIE = "kb_session"
SESSION_SECONDS = 8 * 3600


def sign(user: str, key: str, now: float | None = None) -> str:
    expires = int((now or time.time()) + SESSION_SECONDS)
    payload = base64.urlsafe_b64encode(f"{user}|{expires}".encode()).decode()
    mac = hmac.new(key.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{mac}"


def verify(token: str, key: str, now: float | None = None) -> str | None:
    payload, _, mac = token.partition(".")
    expected = hmac.new(key.encode(), payload.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(mac, expected):
        return None
    try:
        user, expires = base64.urlsafe_b64decode(payload.encode()).decode().rsplit("|", 1)
    except ValueError:
        return None
    return user if int(expires) >= (now or time.time()) else None


def current_user(request: Request) -> str:
    settings: Settings = request.app.state.settings
    if settings.auth_mode == "dev":
        return settings.dev_user
    token = request.cookies.get(COOKIE)
    user = verify(token, settings.session_key or "") if token and settings.session_key else None
    if user is None:
        raise Problem(401, "Cần đăng nhập")
    return user


def is_admin(settings: Settings, user: str) -> bool:
    return settings.auth_mode == "dev" or user in settings.admins


def _host(url: str) -> str:
    return urlsplit(url).netloc.lower()


def require_same_origin(request: Request) -> None:
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    origin = request.headers.get("origin")
    if not origin:
        return
    settings: Settings = request.app.state.settings
    allowed = {request.headers.get("host", "").lower()}
    forwarded = request.headers.get("x-forwarded-host")
    if forwarded:
        allowed.add(forwarded.lower())
    allowed |= {_host(o) for o in settings.allowed_origins}
    if _host(origin) not in allowed:
        raise Problem(403, "Origin không hợp lệ")
