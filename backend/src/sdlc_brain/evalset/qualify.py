"""Thẩm định model cho vai trò guard: chỉ model đạt ngưỡng mới được chặn MR, còn lại chạy bóng."""

from __future__ import annotations

from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import LlmQualification
from .runner import EvalReport

State = Literal["unverified", "shadow", "enabled"]
MIN_RECALL = 0.9
MAX_FALSE_ALARM = 0.1


def state_for(report: EvalReport) -> State:
    recall = report.recall("llm")
    alarm = report.false_alarm_rate("llm")
    if not report.measured_by_model or recall is None or alarm is None:
        return "shadow"
    return "enabled" if recall >= MIN_RECALL and alarm <= MAX_FALSE_ALARM else "shadow"


def record(
    session: Session,
    profile: str,
    role: str,
    prompt_version: str,
    checklist_version: str,
    report: EvalReport,
) -> LlmQualification:
    row = LlmQualification(
        profile=profile,
        role=role,
        prompt_version=prompt_version,
        checklist_version=checklist_version,
        results=report.summary(),
        state=state_for(report),
    )
    session.add(row)
    session.flush()
    return row


def current_state(session: Session, profile: str, role: str, prompt_version: str) -> State:
    row = session.execute(
        select(LlmQualification)
        .where(
            LlmQualification.profile == profile,
            LlmQualification.role == role,
            LlmQualification.prompt_version == prompt_version,
        )
        .order_by(LlmQualification.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if row is None:
        return "unverified"
    return "enabled" if row.state == "enabled" else "shadow"
