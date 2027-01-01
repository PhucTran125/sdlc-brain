"""Cửa kiểm quyền của mọi API nằm trong một dự án.

Người ngoài nhận đúng câu trả lời của dự án không tồn tại; thành viên thiếu quyền nhận 403.
"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import Request
from sqlalchemy.orm import Session

from ..db.models import Account, Project, Submission
from ..services.access import Permission, permissions_of
from ..services.git_access import missing_token
from .deps import SessionDep, UserDep
from .problems import Problem

NO_PROJECT = "Không có dự án"
NO_SUBMISSION = "Không có bài nộp"


def permissions_for(
    request: Request, session: Session, account: Account, project_id: int
) -> frozenset[Permission]:
    if request.app.state.settings.auth_mode == "dev":
        return frozenset(Permission)
    return permissions_of(session, account, project_id)


def require_git_token(session: Session, project: Project, account: Account) -> None:
    server = missing_token(session, project, account)
    if server is not None:
        raise Problem(
            409,
            f"Cần token của bạn trên {server.name}. Nhập ở trang Tài khoản của tôi rồi thử lại",
            code="git_token_required",
        )


def _require(held: frozenset[Permission], needed: Permission, missing: str) -> None:
    if Permission.VIEW not in held:
        raise Problem(404, missing)
    if needed not in held:
        raise Problem(403, "Vai trò của bạn trong dự án không làm được việc này")


def in_project(needed: Permission) -> Callable[..., Project]:
    def check(project_id: int, request: Request, session: SessionDep, user: UserDep) -> Project:
        project = session.get(Project, project_id)
        if project is None:
            raise Problem(404, NO_PROJECT)
        _require(permissions_for(request, session, user, project.id), needed, NO_PROJECT)
        return project

    check.__dict__["access"] = needed
    return check


def in_submission(needed: Permission) -> Callable[..., Submission]:
    def check(
        submission_id: int, request: Request, session: SessionDep, user: UserDep
    ) -> Submission:
        sub = session.get(Submission, submission_id)
        if sub is None:
            raise Problem(404, NO_SUBMISSION)
        _require(permissions_for(request, session, user, sub.project_id), needed, NO_SUBMISSION)
        return sub

    check.__dict__["access"] = needed
    return check
