"""Bài nộp: trạng thái, so sánh hai bên, phát hiện, câu hỏi, trả lời, tiến trình SSE."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from ..db import models as tables
from ..githost import GitHost, GitHostError
from ..services.access import Permission
from ..services.git_access import HostFactory
from ..services.git_errors import explain
from ..services.mr import MergeRequestError, merge, request_opening, sync_review, withdraw
from ..services.submissions import SubmissionError, retry_submission, submit_answers
from .access import in_submission, permissions_for, require_git_token
from .auth import find_account, must_change_password
from .deps import GuardDep, SessionDep, SettingsDep, StoreDep, UserDep, require_ai
from .git_turn import git_turn
from .problems import Problem
from .ratelimit import WriteLimit
from .schemas import (
    AnswersIn,
    CompareOut,
    DraftOut,
    FindingOut,
    QuestionOut,
    RawOut,
    RawWithSegments,
    SegmentOut,
    SourceOut,
    SubmissionOut,
)

router = APIRouter(prefix="/api/submissions", dependencies=[GuardDep, WriteLimit])
TERMINAL = {"passed", "warned", "needs_ba", "escalated", "error", "mr_opened", "merged"}
CanView = Annotated[tables.Submission, Depends(in_submission(Permission.VIEW))]
CanPropose = Annotated[tables.Submission, Depends(in_submission(Permission.PROPOSE))]
CanApprove = Annotated[tables.Submission, Depends(in_submission(Permission.APPROVE))]
CanAnswer = Annotated[tables.Submission, Depends(in_submission(Permission.ANSWER))]


@router.get("/{submission_id}", response_model=SubmissionOut)
def get_submission(sub: CanView) -> tables.Submission:
    return sub


def _project_of(session: Session, sub: tables.Submission) -> tables.Project:
    return session.get_one(tables.Project, sub.project_id)


def _raws_with_segments(session: Session, sub_id: int) -> list[RawWithSegments]:
    raws = session.execute(
        select(tables.RawItem)
        .join(tables.SubmissionRaw, tables.SubmissionRaw.raw_id == tables.RawItem.id)
        .where(tables.SubmissionRaw.submission_id == sub_id)
        .order_by(tables.RawItem.source_rank, tables.RawItem.id)
    ).scalars()
    out = []
    for raw in raws:
        segments = session.execute(
            select(tables.RawSegment)
            .where(tables.RawSegment.raw_id == raw.id)
            .order_by(tables.RawSegment.ordinal)
        ).scalars()
        out.append(
            RawWithSegments(
                raw=RawOut.model_validate(raw),
                segments=[SegmentOut.model_validate(s) for s in segments],
            )
        )
    return out


def _drafts(session: Session, sub_id: int, round_no: int) -> list[DraftOut]:
    rows = session.execute(
        select(tables.DraftItem)
        .where(tables.DraftItem.submission_id == sub_id, tables.DraftItem.round == round_no)
        .order_by(tables.DraftItem.id)
    ).scalars()
    out = []
    for row in rows:
        refs = session.execute(
            select(tables.SourceRef)
            .where(tables.SourceRef.draft_item_id == row.id)
            .order_by(tables.SourceRef.position)
        ).scalars()
        out.append(
            DraftOut(
                kb_id=row.kb_id,
                type=row.type,
                title=row.title,
                path=row.path,
                body_md=row.body_md,
                frontmatter=row.frontmatter,
                sources=[SourceOut.model_validate(r, from_attributes=True) for r in refs],
            )
        )
    return out


def _findings(session: Session, sub_id: int, round_no: int) -> list[tables.Finding]:
    return list(
        session.execute(
            select(tables.Finding)
            .where(tables.Finding.submission_id == sub_id, tables.Finding.round == round_no)
            .order_by(tables.Finding.id)
        ).scalars()
    )


@router.get("/{submission_id}/compare", response_model=CompareOut)
def compare(sub: CanView, session: SessionDep) -> CompareOut:
    return CompareOut(
        round=sub.round,
        raws=_raws_with_segments(session, sub.id),
        items=_drafts(session, sub.id, sub.round),
        findings=[FindingOut.model_validate(f) for f in _findings(session, sub.id, sub.round)],
    )


@router.get("/{submission_id}/findings", response_model=list[FindingOut])
def findings(sub: CanView, session: SessionDep, round: int | None = None) -> list[tables.Finding]:
    return _findings(session, sub.id, round or sub.round)


@router.get("/{submission_id}/questions", response_model=list[QuestionOut])
def questions(sub: CanView, session: SessionDep) -> list[tables.Question]:
    query = select(tables.Question).where(tables.Question.submission_id == sub.id)
    return list(session.execute(query.order_by(tables.Question.id)).scalars())


@router.post("/{submission_id}/answers", response_model=SubmissionOut)
def answer(
    sub: CanAnswer,
    body: AnswersIn,
    request: Request,
    session: SessionDep,
    store: StoreDep,
    settings: SettingsDep,
    user: UserDep,
) -> tables.Submission:
    require_ai(request)
    require_git_token(session, _project_of(session, sub), user)
    try:
        return submit_answers(
            session,
            store,
            submission_id=sub.id,
            answers=body.answers,
            user=user,
            max_bytes=settings.max_upload_bytes,
        )
    except SubmissionError as exc:
        raise Problem(409, str(exc)) from exc


@router.post("/{submission_id}/retry", response_model=SubmissionOut)
def retry(
    sub: CanPropose, request: Request, session: SessionDep, user: UserDep
) -> tables.Submission:
    require_ai(request)
    require_git_token(session, _project_of(session, sub), user)
    try:
        return retry_submission(session, sub.id, user)
    except SubmissionError as exc:
        raise Problem(409, str(exc)) from exc


@router.post("/{submission_id}/merge-request", status_code=202, response_model=SubmissionOut)
def request_merge_request(sub: CanPropose, session: SessionDep, user: UserDep) -> tables.Submission:
    project = _project_of(session, sub)
    if project.git_server_id is None:
        raise Problem(409, "Dự án chưa cấu hình kho Git")
    require_git_token(session, project, user)
    try:
        request_opening(session, sub, user)
    except MergeRequestError as exc:
        raise Problem(409, str(exc)) from exc
    return sub


GitAction = Callable[[Session, int, tables.Account, GitHost | None], tables.Submission | str]


def _on_git(
    action: GitAction, sub: tables.Submission, request: Request, session: Session, user: UserDep
) -> tables.Submission:
    project = _project_of(session, sub)
    require_git_token(session, project, user)
    hosts: HostFactory = request.app.state.hosts
    try:
        with git_turn(request, session):
            action(session, sub.id, user, hosts(session, project, user))
    except MergeRequestError as exc:
        raise Problem(409, str(exc)) from exc
    except GitHostError as exc:
        raise Problem(409, explain(exc, "đọc kho")) from exc
    return sub


@router.post("/{submission_id}/merge", response_model=SubmissionOut)
def merge_into_repo(
    sub: CanApprove, request: Request, session: SessionDep, user: UserDep
) -> tables.Submission:
    return _on_git(merge, sub, request, session, user)


@router.post("/{submission_id}/withdraw", response_model=SubmissionOut)
def withdraw_proposal(
    sub: CanPropose, request: Request, session: SessionDep, user: UserDep
) -> tables.Submission:
    return _on_git(withdraw, sub, request, session, user)


@router.post("/{submission_id}/sync-review", response_model=SubmissionOut)
def sync(sub: CanView, request: Request, session: SessionDep, user: UserDep) -> tables.Submission:
    return _on_git(sync_review, sub, request, session, user)


@router.get("/{submission_id}/report", response_model=dict[str, str])
def report(sub: CanView, session: SessionDep) -> dict[str, str]:
    lines = [
        f"- {f.criterion} ({f.severity}){' [hạ cấp]' if f.demoted else ''}: {f.message}"
        for f in _findings(session, sub.id, sub.round)
    ]
    return {"verdict": sub.verdict or "", "markdown": "\n".join(lines)}


def _snapshot(request: Request, submission_id: int) -> dict[str, object] | None:
    sessions: sessionmaker[Session] = request.app.state.sessions
    with sessions() as session:
        account = find_account(request, session)
        sub = session.get(tables.Submission, submission_id)
        if account is None or sub is None or must_change_password(request, account):
            return None
        if Permission.VIEW not in permissions_for(request, session, account, sub.project_id):
            return None
        return {"status": sub.status, "round": sub.round, "verdict": sub.verdict}


async def _stream(request: Request, submission_id: int, interval: float) -> AsyncIterator[str]:
    last: dict[str, object] | None = None
    while not await request.is_disconnected():
        current = await run_in_threadpool(_snapshot, request, submission_id)
        if current is None:
            return
        if current != last:
            last = current
            yield f"data: {json.dumps(current)}\n\n"
        if current["status"] in TERMINAL:
            return
        await asyncio.sleep(interval)


@router.get("/{submission_id}/events")
def events(sub: CanView, request: Request, session: SessionDep) -> StreamingResponse:
    session.commit()
    interval: float = request.app.state.sse_interval
    return StreamingResponse(
        _stream(request, sub.id, interval),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
