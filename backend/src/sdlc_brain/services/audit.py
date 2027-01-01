"""Nhật ký thao tác: ai làm gì với cái gì. Không ghi nội dung tài liệu, mật khẩu hay token."""

from __future__ import annotations

from sqlalchemy.orm import Session

from ..db.models import Account, AuditEvent

SYSTEM = "system"


def record(
    session: Session,
    actor: Account | None,
    action: str,
    subject_type: str,
    subject_id: str | int,
    **detail: object,
) -> None:
    session.add(
        AuditEvent(
            actor=actor.code if actor else SYSTEM,
            actor_id=actor.id if actor else None,
            action=action,
            subject_type=subject_type,
            subject_id=str(subject_id),
            detail=detail,
        )
    )
