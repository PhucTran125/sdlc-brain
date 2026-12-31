"""Ai đang gọi: phiên đăng nhập trong cookie, hoặc một tài khoản cố định ở chế độ dev."""

from __future__ import annotations

from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, Request, Response
from sqlalchemy.orm import Session

from ..db.models import Account
from ..services.accounts import SESSION_SECONDS, account_of, dev_account, has_real_users
from ..settings import Settings
from .database import SessionDep
from .problems import Problem

COOKIE = "kb_session"


def set_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        COOKIE,
        token,
        max_age=SESSION_SECONDS,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )


def find_account(request: Request, session: Session) -> Account | None:
    settings: Settings = request.app.state.settings
    if settings.auth_mode == "dev":
        if has_real_users(session):
            raise Problem(
                503,
                "Cơ sở dữ liệu này đã có người dùng thật nên không chạy ở chế độ dev."
                " Đặt KB_AUTH_MODE=password rồi khởi động lại",
            )
        return dev_account(session, settings.dev_user)
    return account_of(session, request.cookies.get(COOKIE))


def any_account(request: Request, session: SessionDep) -> Account:
    account = find_account(request, session)
    if account is None:
        raise Problem(401, "Cần đăng nhập")
    return account


def must_change_password(request: Request, account: Account) -> bool:
    settings: Settings = request.app.state.settings
    return settings.auth_mode == "password" and account.temp_password_until is not None


def current_account(request: Request, account: Annotated[Account, Depends(any_account)]) -> Account:
    if must_change_password(request, account):
        raise Problem(
            403, "Cần đặt mật khẩu mới trước khi dùng tiếp", code="password_change_required"
        )
    return account


def admin_account(account: Annotated[Account, Depends(current_account)]) -> Account:
    if not account.is_admin:
        raise Problem(403, "Chỉ quản trị hệ thống làm được việc này")
    return account


AnyAccountDep = Annotated[Account, Depends(any_account)]
UserDep = Annotated[Account, Depends(current_account)]
AdminDep = Annotated[Account, Depends(admin_account)]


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
