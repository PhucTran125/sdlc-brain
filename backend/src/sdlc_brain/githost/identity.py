"""Hỏi Git xem một token là của ai, còn hạn tới bao giờ và có đủ quyền không."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

import httpx

from .base import GitHostError
from .http import Api


@dataclass(frozen=True)
class GitIdentity:
    username: str
    expires_at: dt.date | None = None


class TokenRejected(GitHostError):
    def __init__(self, message: str) -> None:
        super().__init__(message, plain=True)


def _date(value: object) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _user(api: Api, path: str, permission: str) -> httpx.Response:
    try:
        return api.request("GET", path)
    except GitHostError as exc:
        if exc.status == 401:
            raise TokenRejected("Token chưa đúng, đã hết hạn hoặc đã bị thu hồi") from exc
        if exc.status == 403:
            raise TokenRejected(f"Token thiếu quyền {permission}") from exc
        raise


def _gitlab(base_url: str, token: str, transport: httpx.BaseTransport | None) -> GitIdentity:
    api = Api(base_url, {"PRIVATE-TOKEN": token}, transport)
    username = str(_user(api, "/api/v4/user", "User: Read").json()["username"])
    try:
        about = api.call("GET", "/api/v4/personal_access_tokens/self")
    except GitHostError as exc:
        if exc.status in {403, 404}:
            return GitIdentity(username)
        raise
    scopes = set(about.get("scopes") or [])
    if scopes and "api" not in scopes and not about.get("granular_scopes"):
        raise TokenRejected("Token chưa mở được MR và merge: cần quyền api")
    return GitIdentity(username, _date(about.get("expires_at")))


def _github(base_url: str, token: str, transport: httpx.BaseTransport | None) -> GitIdentity:
    reply = _user(Api(base_url, {"Authorization": f"Bearer {token}"}, transport), "/user", "user")
    until = reply.headers.get("github-authentication-token-expiration", "")
    return GitIdentity(str(reply.json()["login"]), _date(until))


def identify(
    kind: str, base_url: str, token: str, transport: httpx.BaseTransport | None = None
) -> GitIdentity:
    look = _github if kind == "github" else _gitlab
    try:
        return look(base_url, token, transport)
    except (KeyError, TypeError, ValueError) as exc:
        raise GitHostError("Địa chỉ này không trả lời như một máy chủ Git", plain=True) from exc
