"""Đăng nhập bằng mã nhân viên, đổi mật khẩu, đăng xuất."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field

from ..db.models import Account
from ..services import accounts as svc
from .auth import COOKIE, AnyAccountDep, must_change_password, set_cookie
from .deps import GuardDep, SessionDep, SettingsDep, has_ai
from .problems import Problem
from .ratelimit import client_of, spend

router = APIRouter(prefix="/api/auth", dependencies=[GuardDep])
WINDOW = 15 * 60
PER_ADDRESS, PER_PAIR, PER_CODE = 300, 10, 50


class LoginIn(BaseModel):
    code: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=1024)


class PasswordIn(BaseModel):
    current: str = Field(min_length=1, max_length=1024)
    new: str = Field(min_length=1, max_length=1024)


class MeOut(BaseModel):
    code: str
    name: str
    is_admin: bool
    must_change_password: bool
    auth_mode: Literal["dev", "password"]
    ai_mode: Literal["demo", "none"]


def _me(request: Request, account: Account) -> MeOut:
    return MeOut(
        code=account.code,
        name=account.name,
        is_admin=account.is_admin,
        must_change_password=must_change_password(request, account),
        auth_mode=request.app.state.settings.auth_mode,
        ai_mode="demo" if has_ai(request) else "none",
    )


def _spend_login(request: Request, code: str) -> None:
    address, key = client_of(request), svc.code_key(code)
    spend(request, ("login-address", address), PER_ADDRESS, WINDOW)
    spend(request, ("login-pair", f"{address}|{key}"), PER_PAIR, WINDOW)
    spend(request, ("login-code", key), PER_CODE, WINDOW)


@router.get("/me", response_model=MeOut)
def me(request: Request, account: AnyAccountDep) -> MeOut:
    return _me(request, account)


@router.post("/login", response_model=MeOut)
def login(
    body: LoginIn, request: Request, response: Response, session: SessionDep, settings: SettingsDep
) -> MeOut:
    if settings.auth_mode == "dev":
        raise Problem(409, "Đang ở chế độ dev, không cần đăng nhập")
    _spend_login(request, body.code)
    try:
        account, token = svc.sign_in(session, body.code, body.password)
    except svc.SignInRefused as exc:
        raise Problem(403 if exc.known else 401, str(exc)) from exc
    set_cookie(response, token, settings)
    return _me(request, account)


@router.post("/password", status_code=204)
def change_password(
    body: PasswordIn,
    request: Request,
    session: SessionDep,
    settings: SettingsDep,
    account: AnyAccountDep,
) -> Response:
    if settings.auth_mode == "dev":
        raise Problem(409, "Chế độ dev không có mật khẩu")
    spend(request, ("password", str(account.id)), PER_PAIR, WINDOW)
    try:
        token = svc.change_password(session, account, body.current, body.new)
    except svc.WrongPassword as exc:
        raise Problem(403, str(exc)) from exc
    except svc.AccountError as exc:
        raise Problem(422, str(exc)) from exc
    response = Response(status_code=204)
    set_cookie(response, token, settings)
    return response


@router.post("/logout", status_code=204)
def logout(request: Request, session: SessionDep) -> Response:
    svc.sign_out(session, request.cookies.get(COOKIE))
    response = Response(status_code=204)
    response.delete_cookie(COOKIE)
    return response
