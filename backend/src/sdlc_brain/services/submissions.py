"""Tạo bài nộp, nhận câu trả lời của BA, xếp job xử lý."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import models as db
from ..db import queue
from ..ingest import UploadRejected
from ..store import RawStore
from .ingest import ingest_raw

ANSWERABLE = {"needs_ba", "escalated"}


class SubmissionError(Exception):
    pass


def _audit(session: Session, user: str, action: str, sub: db.Submission, **detail: object) -> None:
    session.add(
        db.AuditEvent(
            actor=user,
            action=action,
            subject_type="submission",
            subject_id=str(sub.id),
            detail=dict(detail),
        )
    )


def create_submission(
    session: Session, *, project_id: int, raw_ids: list[int], title: str, user: str
) -> db.Submission:
    if not raw_ids:
        raise SubmissionError("bài nộp cần ít nhất một file")
    found = session.execute(
        select(db.RawItem.id).where(db.RawItem.id.in_(raw_ids), db.RawItem.project_id == project_id)
    ).scalars()
    if set(found) != set(raw_ids):
        raise SubmissionError("có file không thuộc dự án")
    sub = db.Submission(project_id=project_id, title=title, created_by=user, status="queued")
    session.add(sub)
    session.flush()
    for raw_id in sorted(set(raw_ids)):
        session.add(db.SubmissionRaw(submission_id=sub.id, raw_id=raw_id))
    queue.enqueue(session, "process", {"submission_id": sub.id})
    _audit(session, user, "submission.create", sub, raws=sorted(set(raw_ids)))
    return sub


def _answers_markdown(answers: dict[str, str]) -> str:
    return "# Trả lời của BA\n\n" + "\n".join(
        f"- {kb_id}: {text}" for kb_id, text in answers.items()
    )


def submit_answers(
    session: Session,
    store: RawStore,
    *,
    submission_id: int,
    answers: dict[str, str],
    user: str,
    max_bytes: int,
) -> db.Submission:
    sub = session.get(db.Submission, submission_id, with_for_update=True)
    if sub is None:
        raise SubmissionError("không có bài nộp")
    if sub.status not in ANSWERABLE:
        raise SubmissionError(f"bài nộp đang ở trạng thái {sub.status}, chưa nhận trả lời")
    clean = {k: v.strip() for k, v in answers.items() if v.strip()}
    rows = {
        q.kb_id: q
        for q in session.execute(
            select(db.Question).where(
                db.Question.submission_id == sub.id, db.Question.state == "open"
            )
        ).scalars()
    }
    unknown = set(clean) - set(rows)
    if not clean or unknown:
        raise SubmissionError(f"câu hỏi không tồn tại hoặc đã trả lời: {sorted(unknown)}")
    try:
        raw = ingest_raw(
            session,
            store,
            project_id=sub.project_id,
            name=f"tra-loi-{sub.id}-r{sub.round}.md",
            data=_answers_markdown(clean).encode(),
            user=user,
            max_bytes=max_bytes,
            kind_override="ba-answer",
        )
    except UploadRejected as exc:
        raise SubmissionError(str(exc)) from exc
    session.merge(db.SubmissionRaw(submission_id=sub.id, raw_id=raw.id))
    for kb_id, text in clean.items():
        rows[kb_id].state = "answered"
        rows[kb_id].answer_raw_id = raw.id
        rows[kb_id].answer_text = text
    sub.status = "queued"
    queue.enqueue(session, "repair", {"submission_id": sub.id})
    _audit(session, user, "submission.answer", sub, questions=sorted(clean))
    return sub


def retry_submission(session: Session, submission_id: int, user: str) -> db.Submission:
    sub = session.get(db.Submission, submission_id, with_for_update=True)
    if sub is None or sub.status != "error":
        raise SubmissionError("chỉ chạy lại được bài nộp bị lỗi")
    sub.status = "queued"
    sub.error = None
    kind = "repair" if sub.round > 0 else "process"
    queue.enqueue(session, kind, {"submission_id": sub.id})
    _audit(session, user, "submission.retry", sub)
    return sub
