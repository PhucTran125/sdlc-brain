"""Phụ thuộc dùng chung của các route."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session, sessionmaker

from ..db import models as tables
from ..settings import Settings
from ..store import RawStore
from .auth import current_user, require_same_origin
from .problems import Problem


def get_session(request: Request) -> Iterator[Session]:
    factory: sessionmaker[Session] = request.app.state.sessions
    with factory() as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_store(request: Request) -> RawStore:
    store: RawStore = request.app.state.store
    return store


SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
StoreDep = Annotated[RawStore, Depends(get_store)]
UserDep = Annotated[str, Depends(current_user)]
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
