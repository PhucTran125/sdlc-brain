"""Phụ thuộc dùng chung của các route."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from ..settings import Settings
from ..store import RawStore
from .auth import AdminDep, UserDep, require_same_origin
from .database import SessionDep
from .problems import Problem


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_store(request: Request) -> RawStore:
    store: RawStore = request.app.state.store
    return store


SettingsDep = Annotated[Settings, Depends(get_settings)]
StoreDep = Annotated[RawStore, Depends(get_store)]
GuardDep = Depends(require_same_origin)


def has_ai(request: Request) -> bool:
    return request.app.state.providers is not None


def require_ai(request: Request) -> None:
    if not has_ai(request):
        raise Problem(
            409,
            "Ứng dụng chưa có cách chạy AI: máy chủ không dùng AI chung,"
            " cách chạy bằng agent của bạn sẽ có ở bản sau",
            code="ai_not_ready",
        )


__all__ = [
    "AdminDep",
    "GuardDep",
    "SessionDep",
    "SettingsDep",
    "StoreDep",
    "UserDep",
    "has_ai",
    "require_ai",
]
