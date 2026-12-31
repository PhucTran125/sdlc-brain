"""Đăng nhập GitHub OAuth: state chống CSRF, cookie phiên ký HMAC, danh sách người được phép."""

from __future__ import annotations

import hmac
import secrets
from typing import Annotated, Literal
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response
from pydantic import BaseModel

from ..settings import Settings
from .auth import COOKIE, SESSION_SECONDS, current_user, is_admin, sign
from .deps import GuardDep, SettingsDep, has_ai
from .problems import Problem
from .ratelimit import limit

STATE_COOKIE = "kb_oauth_state"
router = APIRouter(prefix="/api/auth", dependencies=[GuardDep])
Login = Depends(limit("login", 20, 60))


class MeOut(BaseModel):
    user: str
    is_admin: bool
    auth_mode: str
    ai_mode: Literal["demo", "none"]


def _redirect_uri(settings: Settings) -> str:
    return f"{(settings.public_url or '').rstrip('/')}/api/auth/callback"


def _cookie(response: Response, name: str, value: str, settings: Settings, seconds: int) -> None:
    response.set_cookie(
        name, value, max_age=seconds, httponly=True, samesite="lax", secure=settings.cookie_secure
    )


def _allowed(settings: Settings, login: str) -> bool:
    names = {n.lower() for n in [*settings.allowed_users, *settings.admins]}
    return login.lower() in names


@router.get("/me", response_model=MeOut)
def me(
    request: Request, settings: SettingsDep, user: Annotated[str, Depends(current_user)]
) -> MeOut:
    return MeOut(
        user=user,
        is_admin=is_admin(settings, user),
        auth_mode=settings.auth_mode,
        ai_mode="demo" if has_ai(request) else "none",
    )


@router.get("/login", dependencies=[Login])
def login(settings: SettingsDep) -> RedirectResponse:
    if settings.auth_mode != "oauth":
        raise Problem(409, "Đang ở chế độ dev, không cần đăng nhập")
    state = secrets.token_urlsafe(24)
    query = urlencode(
        {
            "client_id": settings.oauth_client_id,
            "redirect_uri": _redirect_uri(settings),
            "scope": "read:user",
            "state": state,
        }
    )
    response = RedirectResponse(f"{settings.github_url}/login/oauth/authorize?{query}")
    _cookie(response, STATE_COOKIE, state, settings, 600)
    return response


def _exchange(request: Request, settings: Settings, code: str) -> str:
    transport: httpx.BaseTransport | None = request.app.state.oauth_transport
    with httpx.Client(
        transport=transport, timeout=15, headers={"Accept": "application/json"}
    ) as http:
        token = (
            http.post(
                f"{settings.github_url}/login/oauth/access_token",
                data={
                    "client_id": settings.oauth_client_id,
                    "client_secret": settings.oauth_client_secret,
                    "code": code,
                    "redirect_uri": _redirect_uri(settings),
                },
            )
            .json()
            .get("access_token")
        )
        if not token:
            raise Problem(401, "GitHub không cấp token cho mã này")
        profile = http.get(
            f"{settings.github_api_url}/user", headers={"Authorization": f"Bearer {token}"}
        ).json()
    name = profile.get("login")
    if not isinstance(name, str) or not name:
        raise Problem(401, "Không đọc được tên đăng nhập GitHub")
    return name


@router.get("/callback", dependencies=[Login])
def callback(request: Request, settings: SettingsDep, code: str = "", state: str = "") -> Response:
    expected = request.cookies.get(STATE_COOKIE, "")
    if not code or not expected or not hmac.compare_digest(state, expected):
        raise Problem(400, "Trạng thái đăng nhập không hợp lệ, hãy đăng nhập lại")
    try:
        name = _exchange(request, settings, code)
    except httpx.HTTPError as exc:
        raise Problem(502, "Không gọi được GitHub, thử lại sau") from exc
    if not _allowed(settings, name):
        raise Problem(403, f"Tài khoản {name} chưa được cấp quyền dùng ứng dụng")
    response = RedirectResponse("/", status_code=303)
    _cookie(response, COOKIE, sign(name, settings.session_key or ""), settings, SESSION_SECONDS)
    response.delete_cookie(STATE_COOKIE)
    return response


@router.post("/logout", status_code=204)
def logout() -> Response:
    response = Response(status_code=204)
    response.delete_cookie(COOKIE)
    return response
