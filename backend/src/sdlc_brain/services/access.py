"""Vai trò theo dự án và quyền của từng vai trò. Nơi duy nhất quyết định ai làm được gì."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import Account, ProjectMember


class Permission(StrEnum):
    VIEW = "project.view"
    PROPOSE = "kb.propose"
    ANSWER = "kb.answer"
    APPROVE = "kb.approve"
    MEMBERS_VIEW = "members.view"
    MEMBERS_EDIT = "members.edit"
    CONFIGURE = "project.configure"


class Role(StrEnum):
    VIEWER = "viewer"
    BA = "ba"
    TESTER = "tester"
    DEV = "dev"
    DEV_LEADER = "dev_leader"
    TECH_LEAD = "tech_lead"
    PM = "pm"
    PROJECT_ADMIN = "project_admin"


@dataclass(frozen=True)
class RoleText:
    name: str
    hint: str


ROLE_TEXT: dict[Role, RoleText] = {
    Role.VIEWER: RoleText("Viewer", "Chỉ xem tài liệu và kết quả"),
    Role.BA: RoleText("BA", "Đưa tài liệu, trả lời câu hỏi, duyệt vào kho"),
    Role.TESTER: RoleText("Tester", "Đưa tài liệu và đề xuất"),
    Role.DEV: RoleText("Dev", "Đưa tài liệu và đề xuất"),
    Role.DEV_LEADER: RoleText("Dev leader", "Như Dev, thêm trả lời câu hỏi và duyệt vào kho"),
    Role.TECH_LEAD: RoleText("Tech lead", "Đề xuất, trả lời câu hỏi và duyệt vào kho"),
    Role.PM: RoleText("PM", "Theo dõi dự án và thành viên"),
    Role.PROJECT_ADMIN: RoleText("Quản trị dự án", "Quản lý thành viên và cấu hình kho"),
}

PERMISSION_TEXT: dict[Permission, str] = {
    Permission.VIEW: "Xem dự án, tài liệu, lô, báo cáo",
    Permission.PROPOSE: "Tải tài liệu, tạo lô, chạy lại lô lỗi, mở MR đề xuất",
    Permission.ANSWER: "Trả lời câu hỏi của lô",
    Permission.APPROVE: "Duyệt và merge vào kho",
    Permission.MEMBERS_VIEW: "Xem danh sách thành viên",
    Permission.MEMBERS_EDIT: "Thêm, bớt thành viên và vai trò",
    Permission.CONFIGURE: "Đổi tên dự án, cấu hình kho",
}

_READ = frozenset({Permission.VIEW})
_WORK = _READ | {Permission.PROPOSE}
_APPROVE = _WORK | {Permission.ANSWER, Permission.APPROVE}
_MANAGE = _READ | {Permission.MEMBERS_VIEW, Permission.MEMBERS_EDIT, Permission.CONFIGURE}

GRANTS: dict[Role, frozenset[Permission]] = {
    Role.VIEWER: _READ,
    Role.BA: _APPROVE,
    Role.TESTER: _WORK,
    Role.DEV: _WORK,
    Role.DEV_LEADER: _APPROVE | {Permission.MEMBERS_VIEW},
    Role.TECH_LEAD: _APPROVE | {Permission.MEMBERS_VIEW},
    Role.PM: _READ | {Permission.MEMBERS_VIEW},
    Role.PROJECT_ADMIN: _MANAGE,
}
SYSTEM_ADMIN = _MANAGE


def known_roles(values: list[str]) -> list[Role]:
    return [role for role in Role if role.value in values]


def roles_in(session: Session, account: Account, project_id: int) -> list[Role]:
    rows = session.scalars(
        select(ProjectMember.role).where(
            ProjectMember.account_id == account.id, ProjectMember.project_id == project_id
        )
    )
    return known_roles(list(rows))


def permissions_of(session: Session, account: Account, project_id: int) -> frozenset[Permission]:
    held = SYSTEM_ADMIN if account.is_admin else frozenset[Permission]()
    for role in roles_in(session, account, project_id):
        held |= GRANTS[role]
    return held
