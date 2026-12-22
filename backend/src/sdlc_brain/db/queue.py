"""Hàng đợi job trong PostgreSQL (ADR-0002): SELECT ... FOR UPDATE SKIP LOCKED."""

from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import ColumnElement, select, update
from sqlalchemy.orm import Session

from .models import Job

BACKOFF_SECONDS = 5


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def enqueue(
    session: Session,
    kind: str,
    payload: dict[str, Any],
    *,
    delay_seconds: float = 0,
    max_attempts: int = 3,
) -> int:
    job = Job(
        kind=kind,
        payload=payload,
        max_attempts=max_attempts,
        run_after=_now() + dt.timedelta(seconds=delay_seconds),
    )
    session.add(job)
    session.flush()
    return job.id


def reap_stale(session: Session, visibility_seconds: int) -> int:
    cutoff = _now() - dt.timedelta(seconds=visibility_seconds)
    result = session.execute(
        update(Job)
        .where(Job.status == "running", Job.locked_at < cutoff, Job.attempts < Job.max_attempts)
        .values(status="queued", locked_by=None, locked_at=None)
    )
    return int(getattr(result, "rowcount", 0) or 0)


def bury_stale(session: Session, visibility_seconds: int) -> list[Job]:
    cutoff = _now() - dt.timedelta(seconds=visibility_seconds)
    query = (
        select(Job)
        .where(Job.status == "running", Job.locked_at < cutoff, Job.attempts >= Job.max_attempts)
        .with_for_update(skip_locked=True)
    )
    jobs = list(session.execute(query).scalars())
    for job in jobs:
        job.status = "dead"
        job.last_error = "worker dừng giữa chừng quá số lần cho phép"
        job.locked_by = None
        job.locked_at = None
    session.flush()
    return jobs


def _owned(job_id: int, attempt: int | None) -> list[ColumnElement[bool]]:
    if attempt is None:
        return [Job.id == job_id]
    return [Job.id == job_id, Job.status == "running", Job.attempts == attempt]


def touch(session: Session, job_id: int, attempt: int) -> bool:
    result = session.execute(update(Job).where(*_owned(job_id, attempt)).values(locked_at=_now()))
    return bool(getattr(result, "rowcount", 0))


def claim(session: Session, worker_id: str, visibility_seconds: int = 600) -> Job | None:
    reap_stale(session, visibility_seconds)
    query = (
        select(Job)
        .where(Job.status == "queued", Job.run_after <= _now())
        .order_by(Job.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    job = session.execute(query).scalar_one_or_none()
    if job is None:
        return None
    job.status = "running"
    job.attempts += 1
    job.locked_by = worker_id
    job.locked_at = _now()
    session.flush()
    return job


def complete(session: Session, job_id: int, attempt: int | None = None) -> bool:
    result = session.execute(
        update(Job)
        .where(*_owned(job_id, attempt))
        .values(status="done", locked_by=None, locked_at=None)
    )
    return bool(getattr(result, "rowcount", 0))


def fail(session: Session, job_id: int, error: str, attempt: int | None = None) -> str:
    query = select(Job).where(*_owned(job_id, attempt)).with_for_update()
    job = session.execute(query.execution_options(populate_existing=True)).scalar_one_or_none()
    if job is None:
        return "missing" if attempt is None else "lost"
    job.last_error = error[:2000]
    job.locked_by = None
    job.locked_at = None
    if job.attempts >= job.max_attempts:
        job.status = "dead"
    else:
        job.status = "queued"
        job.run_after = _now() + dt.timedelta(seconds=BACKOFF_SECONDS * 2**job.attempts)
    return job.status
