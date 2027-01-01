"""Thành viên dự án và bảng vai trò."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from ..db.models import Account, Project
from ..services import members as svc
from ..services.access import (
    GRANTS,
    PERMISSION_TEXT,
    ROLE_TEXT,
    SYSTEM_ADMIN,
    Permission,
    Role,
)
from .access import in_project
from .deps import GuardDep, SessionDep, UserDep
from .problems import Problem
from .ratelimit import WriteLimit
from .schemas import Out

router = APIRouter(prefix="/api", dependencies=[GuardDep, WriteLimit])
CanSee = Annotated[Project, Depends(in_project(Permission.MEMBERS_VIEW))]
CanEdit = Annotated[Project, Depends(in_project(Permission.MEMBERS_EDIT))]


class RolesIn(BaseModel):
    roles: list[Role] = Field(min_length=1, max_length=20)


class MemberOut(BaseModel):
    account_id: int
    code: str
    name: str
    is_active: bool
    roles: list[Role]


class CandidateOut(Out):
    id: int
    code: str
    name: str


class RoleOut(BaseModel):
    key: Role
    name: str
    hint: str
    permissions: list[Permission]


class PermissionOut(BaseModel):
    key: Permission
    name: str


class RoleGuideOut(BaseModel):
    roles: list[RoleOut]
    permissions: list[PermissionOut]
    system_admin: list[Permission]


def _out(member: svc.Member) -> MemberOut:
    account = member.account
    return MemberOut(
        account_id=account.id,
        code=account.code,
        name=account.name,
        is_active=account.is_active,
        roles=member.roles,
    )


def _account_or_404(session: SessionDep, account_id: int) -> Account:
    account = session.get(Account, account_id)
    if account is None:
        raise Problem(404, "Không có tài khoản")
    return account


@router.get("/roles", response_model=RoleGuideOut)
def role_guide(user: UserDep) -> RoleGuideOut:
    return RoleGuideOut(
        roles=[
            RoleOut(
                key=role,
                name=text.name,
                hint=text.hint,
                permissions=[p for p in Permission if p in GRANTS[role]],
            )
            for role, text in ROLE_TEXT.items()
        ],
        permissions=[PermissionOut(key=p, name=name) for p, name in PERMISSION_TEXT.items()],
        system_admin=[p for p in Permission if p in SYSTEM_ADMIN],
    )


@router.get("/projects/{project_id}/members", response_model=list[MemberOut])
def list_members(project: CanSee, session: SessionDep) -> list[MemberOut]:
    return [_out(m) for m in svc.list_members(session, project)]


@router.put("/projects/{project_id}/members/{account_id}", response_model=MemberOut)
def set_member(
    project: CanEdit, account_id: int, body: RolesIn, session: SessionDep, user: UserDep
) -> MemberOut:
    account = _account_or_404(session, account_id)
    try:
        return _out(svc.set_roles(session, project, account, body.roles, user))
    except svc.MemberError as exc:
        raise Problem(409, str(exc)) from exc


@router.delete("/projects/{project_id}/members/{account_id}", status_code=204)
def remove_member(project: CanEdit, account_id: int, session: SessionDep, user: UserDep) -> None:
    account = _account_or_404(session, account_id)
    if not svc.remove(session, project, account, user):
        raise Problem(404, "Người này không ở trong dự án")


@router.get("/projects/{project_id}/candidates", response_model=list[CandidateOut])
def candidates(
    project: CanEdit,
    session: SessionDep,
    q: Annotated[str, Query(min_length=2, max_length=100)],
) -> list[Account]:
    return svc.candidates(session, q)
