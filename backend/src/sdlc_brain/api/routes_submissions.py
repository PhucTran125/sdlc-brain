"""Bài nộp: trạng thái, so sánh hai bên, phát hiện, câu hỏi, trả lời, tiến trình SSE."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from ..db import models as tables
from ..db import queue
from ..githost import GitHostError
from ..services.mr import HostFactory, MergeRequestError, sync_review
from ..services.submissions import SubmissionError, retry_submission, submit_answers
from .deps import AiDep, GuardDep, SessionDep, SettingsDep, StoreDep, UserDep, submission_or_404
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


@router.get("/{submission_id}", response_model=SubmissionOut)
def get_submission(submission_id: int, session: SessionDep, user: UserDep) -> tables.Submission:
    return submission_or_404(session, submission_id)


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
def compare(submission_id: int, session: SessionDep, user: UserDep) -> CompareOut:
    sub = submission_or_404(session, submission_id)
    return CompareOut(
        round=sub.round,
        raws=_raws_with_segments(session, sub.id),
        items=_drafts(session, sub.id, sub.round),
        findings=[FindingOut.model_validate(f) for f in _findings(session, sub.id, sub.round)],
    )


@router.get("/{submission_id}/findings", response_model=list[FindingOut])
def findings(
    submission_id: int, session: SessionDep, user: UserDep, round: int | None = None
) -> list[tables.Finding]:
    sub = submission_or_404(session, submission_id)
    return _findings(session, sub.id, round or sub.round)


@router.get("/{submission_id}/questions", response_model=list[QuestionOut])
def questions(submission_id: int, session: SessionDep, user: UserDep) -> list[tables.Question]:
    sub = submission_or_404(session, submission_id)
    query = select(tables.Question).where(tables.Question.submission_id == sub.id)
    return list(session.execute(query.order_by(tables.Question.id)).scalars())


@router.post("/{submission_id}/answers", response_model=SubmissionOut, dependencies=[AiDep])
def answer(
    submission_id: int,
    body: AnswersIn,
    session: SessionDep,
    store: StoreDep,
    settings: SettingsDep,
    user: UserDep,
) -> tables.Submission:
    try:
        return submit_answers(
            session,
            store,
            submission_id=submission_id,
            answers=body.answers,
            user=user.code,
            max_bytes=settings.max_upload_bytes,
        )
    except SubmissionError as exc:
        raise Problem(409, str(exc)) from exc


@router.post("/{submission_id}/retry", response_model=SubmissionOut, dependencies=[AiDep])
def retry(submission_id: int, session: SessionDep, user: UserDep) -> tables.Submission:
    try:
        return retry_submission(session, submission_id, user.code)
    except SubmissionError as exc:
        raise Problem(409, str(exc)) from exc


@router.post("/{submission_id}/merge-request", status_code=202, response_model=SubmissionOut)
def request_merge_request(
    submission_id: int, session: SessionDep, user: UserDep
) -> tables.Submission:
    sub = submission_or_404(session, submission_id)
    project = session.get(tables.Project, sub.project_id)
    if sub.status not in {"passed", "warned"}:
        raise Problem(409, f"bài nộp ở trạng thái {sub.status}, chưa mở MR được")
    if project is None or project.git_host == "none":
        raise Problem(409, "dự án chưa cấu hình Git host")
    queue.enqueue(session, "mr", {"submission_id": sub.id})
    session.add(
        tables.AuditEvent(
            actor=user.code,
            action="mr.request",
            subject_type="submission",
            subject_id=str(sub.id),
        )
    )
    return sub


@router.post("/{submission_id}/sync-review", response_model=SubmissionOut)
def sync(
    submission_id: int, request: Request, session: SessionDep, user: UserDep
) -> tables.Submission:
    sub = submission_or_404(session, submission_id)
    project = session.get(tables.Project, sub.project_id)
    hosts: HostFactory = request.app.state.hosts
    try:
        sync_review(session, sub.id, hosts(project) if project else None)
    except (MergeRequestError, GitHostError) as exc:
        raise Problem(409, str(exc)) from exc
    return sub


@router.get("/{submission_id}/report", response_model=dict[str, str])
def report(submission_id: int, session: SessionDep, user: UserDep) -> dict[str, str]:
    sub = submission_or_404(session, submission_id)
    lines = [
        f"- {f.criterion} ({f.severity}){' [hạ cấp]' if f.demoted else ''}: {f.message}"
        for f in _findings(session, sub.id, sub.round)
    ]
    return {"verdict": sub.verdict or "", "markdown": "\n".join(lines)}


def _snapshot(sessions: sessionmaker[Session], submission_id: int) -> dict[str, object] | None:
    with sessions() as session:
        sub = session.get(tables.Submission, submission_id)
        if sub is None:
            return None
        return {"status": sub.status, "round": sub.round, "verdict": sub.verdict}


async def _stream(request: Request, submission_id: int, interval: float) -> AsyncIterator[str]:
    sessions: sessionmaker[Session] = request.app.state.sessions
    last: dict[str, object] | None = None
    while not await request.is_disconnected():
        current = await run_in_threadpool(_snapshot, sessions, submission_id)
        if current is None:
            return
        if current != last:
            last = current
            yield f"data: {json.dumps(current)}\n\n"
        if current["status"] in TERMINAL:
            return
        await asyncio.sleep(interval)


@router.get("/{submission_id}/events")
def events(
    submission_id: int, request: Request, session: SessionDep, user: UserDep
) -> StreamingResponse:
    submission_or_404(session, submission_id)
    interval: float = request.app.state.sse_interval
    return StreamingResponse(
        _stream(request, submission_id, interval),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
