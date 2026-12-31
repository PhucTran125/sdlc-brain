"""Thành viên của dự án: thêm, đổi vai trò, gỡ và tìm người để thêm."""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db.models import Account, Project, ProjectMember
from . import audit
from .access import Role, known_roles, roles_in
from .accounts import search_text

CANDIDATES = 10


class MemberError(Exception):
    pass


@dataclass
class Member:
    account: Account
    roles: list[Role] = field(default_factory=list)


def list_members(session: Session, project: Project) -> list[Member]:
    rows = session.execute(
        select(Account, ProjectMember.role)
        .join(ProjectMember, ProjectMember.account_id == Account.id)
        .where(ProjectMember.project_id == project.id)
        .order_by(Account.code_key)
    )
    held: dict[int, tuple[Account, list[str]]] = {}
    for account, role in rows:
        held.setdefault(account.id, (account, []))[1].append(role)
    return [Member(account, known_roles(roles)) for account, roles in held.values()]


def _replace(
    session: Session, project: Project, account: Account, roles: list[Role], actor: Account
) -> None:
    session.get(Project, project.id, with_for_update=True)
    before = roles_in(session, account, project.id)
    session.execute(
        delete(ProjectMember).where(
            ProjectMember.project_id == project.id, ProjectMember.account_id == account.id
        )
    )
    session.add_all(
        ProjectMember(project_id=project.id, account_id=account.id, role=role, added_by_id=actor.id)
        for role in roles
    )
    session.flush()
    audit.record(
        session,
        actor,
        "project.members",
        "project",
        project.id,
        account=account.code,
        before=[str(r) for r in before],
        after=[str(r) for r in roles],
    )


def set_roles(
    session: Session, project: Project, account: Account, roles: list[Role], actor: Account
) -> Member:
    if not account.is_active:
        raise MemberError("Tài khoản đã bị khóa, không thêm vào dự án được")
    wanted = known_roles([str(r) for r in roles])
    _replace(session, project, account, wanted, actor)
    return Member(account, wanted)


def remove(session: Session, project: Project, account: Account, actor: Account) -> bool:
    if not roles_in(session, account, project.id):
        return False
    _replace(session, project, account, [], actor)
    return True


def candidates(session: Session, text: str) -> list[Account]:
    return list(
        session.scalars(
            select(Account)
            .where(
                Account.is_active, Account.search_key.contains(search_text(text), autoescape=True)
            )
            .order_by(Account.code_key)
            .limit(CANDIDATES)
        )
    )
