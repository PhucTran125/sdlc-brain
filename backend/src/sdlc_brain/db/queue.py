"""Hàng đợi job trong PostgreSQL (ADR-0002): SELECT ... FOR UPDATE SKIP LOCKED."""

from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import select, update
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
        .where(Job.status == "running", Job.locked_at < cutoff)
        .values(status="queued", locked_by=None, locked_at=None)
    )
    return int(getattr(result, "rowcount", 0) or 0)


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


def complete(session: Session, job_id: int) -> None:
    session.execute(
        update(Job).where(Job.id == job_id).values(status="done", locked_by=None, locked_at=None)
    )


def fail(session: Session, job_id: int, error: str) -> str:
    job = session.get(Job, job_id)
    if job is None:
        return "missing"
    job.last_error = error[:2000]
    job.locked_by = None
    job.locked_at = None
    if job.attempts >= job.max_attempts:
        job.status = "dead"
    else:
        job.status = "queued"
        job.run_after = _now() + dt.timedelta(seconds=BACKOFF_SECONDS * 2**job.attempts)
    return job.status
