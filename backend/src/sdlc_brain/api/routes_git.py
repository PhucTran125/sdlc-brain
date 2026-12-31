"""Danh sách máy chủ Git do quản trị khai và token của chính người đang đăng nhập."""

from __future__ import annotations

from fastapi import APIRouter, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import GitServer, GitToken
from ..services import audit
from ..services import git_access as svc
from ..vault import VaultError
from .deps import AdminDep, GuardDep, SessionDep, SettingsDep, UserDep
from .git_turn import git_turn
from .problems import Problem
from .ratelimit import WriteLimit, spend
from .schemas_git import GitServerIn, GitServerOut, GitTokenIn, GitTokenOut

router = APIRouter(prefix="/api", dependencies=[GuardDep, WriteLimit])


def _server_or_404(session: Session, server_id: int) -> GitServer:
    server = session.get(GitServer, server_id)
    if server is None:
        raise Problem(404, "Không có máy chủ Git")
    return server


@router.get("/git-servers", response_model=list[GitServerOut])
def list_servers(session: SessionDep, user: UserDep) -> list[GitServer]:
    return list(session.scalars(select(GitServer).order_by(GitServer.name, GitServer.id)))


@router.post("/git-servers", status_code=201, response_model=GitServerOut)
def add_server(body: GitServerIn, session: SessionDep, admin: AdminDep) -> GitServer:
    try:
        server = svc.add_server(session, body.kind, body.name, body.base_url)
    except svc.GitConflict as exc:
        raise Problem(409, str(exc)) from exc
    except (svc.GitSetupError, ValueError) as exc:
        raise Problem(422, str(exc)) from exc
    audit.record(
        session, admin, "git_server.create", "git_server", server.id, base_url=server.base_url
    )
    return server


@router.delete("/git-servers/{server_id}", status_code=204)
def remove_server(server_id: int, session: SessionDep, admin: AdminDep) -> None:
    server = _server_or_404(session, server_id)
    try:
        svc.remove_server(session, server)
    except svc.GitConflict as exc:
        raise Problem(409, str(exc)) from exc
    audit.record(
        session, admin, "git_server.delete", "git_server", server_id, base_url=server.base_url
    )


@router.get("/me/git-tokens", response_model=list[GitTokenOut])
def my_tokens(session: SessionDep, user: UserDep) -> list[GitToken]:
    return list(
        session.scalars(
            select(GitToken).where(GitToken.account_id == user.id).order_by(GitToken.server_id)
        )
    )


@router.put("/me/git-tokens/{server_id}", response_model=GitTokenOut)
def save_my_token(
    server_id: int,
    body: GitTokenIn,
    request: Request,
    session: SessionDep,
    settings: SettingsDep,
    user: UserDep,
) -> GitToken:
    server = _server_or_404(session, server_id)
    spend(request, ("git-token", str(user.id)), 10, 60)
    transport = request.app.state.git_transport
    try:
        with git_turn(request, session):
            row = svc.save_token(session, user, server, body.token, settings, transport)
    except (svc.GitSetupError, VaultError) as exc:
        raise Problem(422, str(exc)) from exc
    audit.record(session, user, "git_token.save", "git_server", server.id)
    return row


@router.delete("/me/git-tokens/{server_id}", status_code=204)
def remove_my_token(server_id: int, session: SessionDep, user: UserDep) -> None:
    row = session.get(GitToken, (user.id, server_id))
    if row is None:
        raise Problem(404, "Bạn chưa lưu token cho máy chủ này")
    session.delete(row)
    audit.record(session, user, "git_token.delete", "git_server", server_id)
