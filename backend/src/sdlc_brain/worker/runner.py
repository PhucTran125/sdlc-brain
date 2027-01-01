"""Vòng lặp worker: nhận job từ hàng đợi Postgres, xử lý, ghi nhận kết quả hoặc lỗi."""

from __future__ import annotations

import logging
import socket
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from ..db import queue
from ..db.models import Job, Project, Submission
from ..githost import GitHostError
from ..guard import GuardConfig, load_guard_config
from ..services.access import Permission, permissions_of
from ..services.accounts import active_account
from ..services.git_access import HostFactory, default_hosts
from ..services.git_errors import explain
from ..services.mr import MergeRequestError, open_merge_request, opening_failed
from ..services.process import abandon_submission, process_submission, repair_submission
from ..services.providers import ProviderFactory
from ..settings import Settings
from ..telemetry import span

log = logging.getLogger("sdlc_brain.worker")
Handler = Callable[[Session, Job], None]
SUBMISSION_JOBS = {"process", "repair"}
BEATS_PER_TIMEOUT = 3


class JobLost(Exception):
    pass


@contextmanager
def heartbeat(
    sessions: sessionmaker[Session], job_id: int, attempt: int, visibility_seconds: int
) -> Iterator[None]:
    stop = threading.Event()

    def beat() -> None:
        while not stop.wait(visibility_seconds / BEATS_PER_TIMEOUT):
            try:
                with sessions() as session:
                    owned = queue.touch(session, job_id, attempt)
                    session.commit()
            except SQLAlchemyError:
                log.warning("không gia hạn được job", extra={"job_id": job_id})
                continue
            if not owned:
                return

    thread = threading.Thread(target=beat, name=f"job-{job_id}", daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join()


def _abandon(session: Session, job: Job, reason: str) -> None:
    if job.kind == "mr":
        sub_id = int(job.payload["submission_id"])
        opening_failed(
            session, sub_id, f"Chưa mở được MR, bấm lại để thử lần nữa ({reason}, job #{job.id})"
        )
    if job.kind in SUBMISSION_JOBS:
        abandon_submission(
            session,
            int(job.payload["submission_id"]),
            f"lỗi khi xử lý ({reason}, job #{job.id}); xem log worker rồi chạy lại",
        )


def _claim(sessions: sessionmaker[Session], me: str, visibility_seconds: int) -> Job | None:
    with sessions() as session:
        for dead in queue.bury_stale(session, visibility_seconds):
            _abandon(session, dead, "worker dừng giữa chừng")
        job = queue.claim(session, me, visibility_seconds)
        session.commit()
        return job


def handlers(
    settings: Settings, factory: ProviderFactory, cfg: GuardConfig, hosts: HostFactory
) -> dict[str, Handler]:
    def process(session: Session, job: Job) -> None:
        sub_id, account_id = int(job.payload["submission_id"]), job.payload.get("account_id")
        process_submission(session, sub_id, settings, factory, cfg, hosts, account_id)

    def repair(session: Session, job: Job) -> None:
        sub_id, account_id = int(job.payload["submission_id"]), job.payload.get("account_id")
        repair_submission(session, sub_id, settings, factory, cfg, hosts, account_id)

    def open_mr(session: Session, job: Job) -> None:
        sub_id = int(job.payload["submission_id"])
        account = active_account(session, job.payload.get("account_id"))
        sub = session.get(Submission, sub_id)
        project = session.get(Project, sub.project_id) if sub else None
        if account is None or project is None:
            opening_failed(session, sub_id, "Tài khoản của người bấm mở MR đã khóa")
            return
        allowed = permissions_of(session, account, project.id)
        if settings.auth_mode != "dev" and Permission.PROPOSE not in allowed:
            opening_failed(session, sub_id, "Người bấm mở MR không còn quyền đề xuất ở dự án này")
            return
        try:
            open_merge_request(session, sub_id, hosts(session, project, account), account)
        except (MergeRequestError, GitHostError) as exc:
            log.warning("chưa mở được MR", exc_info=exc, extra={"submission_id": sub_id})
            session.rollback()
            reason = explain(exc, "mở MR") if isinstance(exc, GitHostError) else str(exc)
            opening_failed(session, sub_id, f"Chưa mở được MR. {reason}")

    return {"process": process, "repair": repair, "mr": open_mr}


def run_once(
    engine: Engine,
    settings: Settings,
    factory: ProviderFactory,
    *,
    cfg: GuardConfig | None = None,
    worker_id: str | None = None,
    hosts: HostFactory | None = None,
    extra: dict[str, Handler] | None = None,
) -> bool:
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    me = worker_id or f"{socket.gethostname()}"
    guard_cfg = cfg or load_guard_config(settings.guard_config)
    table = {
        **handlers(settings, factory, guard_cfg, hosts or default_hosts(settings)),
        **(extra or {}),
    }
    job = _claim(sessions, me, settings.job_visibility_seconds)
    if job is None:
        return False
    job_id, kind, attempt = job.id, job.kind, job.attempts
    started = time.perf_counter()
    with sessions() as session:
        try:
            current = session.get(Job, job_id)
            handler = table.get(kind)
            if current is None or handler is None:
                raise LookupError(f"không có handler cho job {kind}")
            with (
                heartbeat(sessions, job_id, attempt, settings.job_visibility_seconds),
                span(f"job.{kind}", job_id=job_id),
            ):
                handler(session, current)
            if not queue.complete(session, job_id, attempt):
                raise JobLost(f"job {job_id} đã được worker khác nhận")
            session.commit()
            outcome = "done"
        except Exception as exc:
            session.rollback()
            outcome = queue.fail(session, job_id, f"{type(exc).__name__}: {exc}", attempt)
            if outcome == "dead":
                _abandon(session, job, type(exc).__name__)
            session.commit()
            log.error("job lỗi", exc_info=exc, extra={"job_id": job_id, "kind": kind})
    log.info(
        "job xong",
        extra={
            "job_id": job_id,
            "kind": kind,
            "outcome": outcome,
            "ms": round((time.perf_counter() - started) * 1000),
        },
    )
    return True


def run_forever(
    engine: Engine, settings: Settings, factory: ProviderFactory, stop: Callable[[], bool]
) -> None:
    while not stop():
        if not run_once(engine, settings, factory):
            time.sleep(settings.worker_poll_seconds)
