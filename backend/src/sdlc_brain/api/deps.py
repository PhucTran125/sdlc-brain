"""Phụ thuộc dùng chung của các route."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from ..db import models as tables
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


AiDep = Depends(require_ai)


def project_or_404(session: Session, project_id: int) -> tables.Project:
    project = session.get(tables.Project, project_id)
    if project is None:
        raise Problem(404, "Không có dự án")
    return project


def submission_or_404(session: Session, submission_id: int) -> tables.Submission:
    sub = session.get(tables.Submission, submission_id)
    if sub is None:
        raise Problem(404, "Không có bài nộp")
    return sub


__all__ = [
    "AdminDep",
    "AiDep",
    "GuardDep",
    "SessionDep",
    "SettingsDep",
    "StoreDep",
    "UserDep",
    "has_ai",
    "project_or_404",
    "submission_or_404",
]
