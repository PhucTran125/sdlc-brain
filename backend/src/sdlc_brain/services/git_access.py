"""Kho Git của dự án và token cá nhân: mỗi thao tác trên Git dùng token của người bấm."""

from __future__ import annotations

import re
from collections.abc import Callable
from urllib.parse import urlsplit

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db.models import Account, GitServer, GitToken, Project, Submission
from ..githost import GitHost, GitHostError, host_for, identify
from ..settings import Settings
from ..vault import VaultError, hint, seal, unseal
from .accounts import now
from .git_errors import explain

HostFactory = Callable[[Session, Project, Account], GitHost | None]
REPO_LOCK = 7_301
LOCAL_HOSTS = {"localhost", "127.0.0.1"}
TOKEN = re.compile(r"[\x21-\x7e]{8,500}")
REPO = re.compile(r"[A-Za-z0-9_][\w.\-]*(/[A-Za-z0-9_][\w.\-]*)+", re.ASCII)
BRANCH = re.compile(r"[A-Za-z0-9_][\w.\-/]*", re.ASCII)


class GitSetupError(Exception):
    pass


class GitConflict(GitSetupError):
    pass


class GitTokenMissing(GitHostError):
    def __init__(self, server: GitServer) -> None:
        super().__init__(f"Bạn chưa nhập token cho {server.name}", plain=True)


def clean_base_url(raw: str) -> str:
    url = urlsplit(raw.strip())
    host = (url.hostname or "").lower()
    safe = url.scheme == "https" or (url.scheme == "http" and host in LOCAL_HOSTS)
    if not host or not safe:
        raise GitSetupError("Địa chỉ máy chủ Git phải bắt đầu bằng https://")
    if url.username or url.password or url.query or url.fragment:
        raise GitSetupError("Địa chỉ máy chủ Git không được chứa tài khoản hay tham số")
    port = f":{url.port}" if url.port else ""
    return f"{url.scheme}://{host}{port}{url.path.rstrip('/')}"


def clean_repo(raw: str | None) -> str:
    repo = (raw or "").strip().strip("/").removesuffix(".git")
    if not REPO.fullmatch(repo) or ".." in repo:
        raise GitSetupError("Kho cần có dạng nhóm/tên-kho")
    return repo


def clean_branch(raw: str) -> str:
    branch = raw.strip()
    if not BRANCH.fullmatch(branch) or ".." in branch or branch.endswith("/"):
        raise GitSetupError("Tên nhánh gốc không hợp lệ")
    return branch


def add_server(session: Session, kind: str, name: str, base_url: str) -> GitServer:
    url = clean_base_url(base_url)
    if session.scalar(select(GitServer.id).where(GitServer.base_url == url)) is not None:
        raise GitConflict("Máy chủ Git này đã có trong danh sách")
    server = GitServer(kind=kind, name=name, base_url=url)
    session.add(server)
    session.flush()
    return server


def remove_server(session: Session, server: GitServer) -> None:
    used = session.scalar(
        select(func.count()).select_from(Project).where(Project.git_server_id == server.id)
    )
    if used:
        raise GitConflict(f"Còn {used} dự án đang dùng máy chủ này")
    session.delete(server)
    session.flush()


def set_project_repo(
    session: Session, project: Project, server_id: int | None, repo: str | None, branch: str
) -> None:
    if server_id is None:
        wanted: tuple[int | None, str | None, str] = (None, None, "main")
    else:
        if session.get(GitServer, server_id) is None:
            raise GitSetupError("Không có máy chủ Git này")
        wanted = (server_id, clean_repo(repo), clean_branch(branch))
    session.execute(select(func.pg_advisory_xact_lock(REPO_LOCK)))
    session.refresh(project, with_for_update=True)
    if wanted == (project.git_server_id, project.git_project, project.git_base_branch):
        return
    waiting = session.scalar(
        select(func.count())
        .select_from(Submission)
        .where(
            Submission.project_id == project.id,
            Submission.status.in_(("mr_opening", "mr_opened")),
        )
    )
    if waiting:
        raise GitConflict(
            f"Còn {waiting} lô đang có MR ở kho cũ. Vào từng lô để merge, hoặc bấm Rút đề xuất,"
            " rồi mới đổi kho được"
        )
    if wanted[1] is not None and _taken(session, project, server_id, wanted[1]):
        raise GitConflict("Kho này đã được một dự án khác dùng")
    project.git_server_id, project.git_project, project.git_base_branch = wanted
    session.flush()


def _taken(session: Session, project: Project, server_id: int | None, repo: str) -> bool:
    found = session.scalar(
        select(Project.id).where(
            Project.git_server_id == server_id,
            func.lower(Project.git_project) == repo.lower(),
            Project.id != project.id,
        )
    )
    return found is not None


def save_token(
    session: Session,
    account: Account,
    server: GitServer,
    raw: str,
    settings: Settings,
    transport: httpx.BaseTransport | None = None,
) -> GitToken:
    token = raw.strip()
    if not TOKEN.fullmatch(token):
        raise GitSetupError("Token chưa đúng dạng, hãy sao chép lại nguyên chuỗi")
    try:
        who = identify(server.kind, server.base_url, token, transport)
    except GitHostError as exc:
        raise GitSetupError(explain(exc, "đọc tài khoản")) from exc
    row = session.get(GitToken, (account.id, server.id))
    if row is None:
        row = GitToken(account_id=account.id, server_id=server.id)
        session.add(row)
    row.token_sealed = seal(token, settings.secret_key)
    row.hint = hint(token)
    row.username = who.username
    row.expires_at = who.expires_at
    row.updated_at = now()
    session.flush()
    return row


def missing_token(session: Session, project: Project, account: Account) -> GitServer | None:
    if project.git_server_id is None:
        return None
    if session.get(GitToken, (account.id, project.git_server_id)) is not None:
        return None
    return session.get(GitServer, project.git_server_id)


def default_hosts(settings: Settings, transport: httpx.BaseTransport | None = None) -> HostFactory:
    def host_as(session: Session, project: Project, account: Account) -> GitHost | None:
        server = session.get(GitServer, project.git_server_id) if project.git_server_id else None
        if server is None or not project.git_project:
            return None
        row = session.get(GitToken, (account.id, server.id))
        if row is None:
            raise GitTokenMissing(server)
        try:
            token = unseal(row.token_sealed, settings.secret_key)
        except VaultError as exc:
            raise GitHostError(str(exc), plain=True) from exc
        return host_for(
            server.kind,
            server.base_url,
            project.git_project,
            project.git_base_branch,
            token,
            transport,
        )

    return host_as
