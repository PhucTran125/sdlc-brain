"""Vòng lặp worker: nhận job từ hàng đợi Postgres, xử lý, ghi nhận kết quả hoặc lỗi."""

from __future__ import annotations

import logging
import socket
import time
from collections.abc import Callable

from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from ..db import queue
from ..db.models import Job, Project, Submission
from ..guard import GuardConfig, load_guard_config
from ..services.mr import HostFactory, default_hosts, open_merge_request
from ..services.process import process_submission, repair_submission
from ..services.providers import ProviderFactory
from ..services.qualify import run_qualification
from ..settings import Settings
from ..telemetry import span

log = logging.getLogger("sdlc_brain.worker")
Handler = Callable[[Session, Job], None]


def handlers(
    settings: Settings, factory: ProviderFactory, cfg: GuardConfig, hosts: HostFactory
) -> dict[str, Handler]:
    def process(session: Session, job: Job) -> None:
        process_submission(
            session, int(job.payload["submission_id"]), settings, factory, cfg, hosts
        )

    def repair(session: Session, job: Job) -> None:
        repair_submission(session, int(job.payload["submission_id"]), settings, factory, cfg, hosts)

    def open_mr(session: Session, job: Job) -> None:
        sub = session.get(Submission, int(job.payload["submission_id"]))
        project = session.get(Project, sub.project_id) if sub else None
        open_merge_request(
            session, int(job.payload["submission_id"]), hosts(project) if project else None
        )

    def qualify(session: Session, job: Job) -> None:
        run_qualification(session, settings, cfg)

    return {"process": process, "repair": repair, "mr": open_mr, "qualify": qualify}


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
    with sessions() as session:
        job = queue.claim(session, me, settings.job_visibility_seconds)
        session.commit()
        if job is None:
            return False
        job_id, kind = job.id, job.kind
    started = time.perf_counter()
    with sessions() as session:
        try:
            current = session.get(Job, job_id)
            handler = table.get(kind)
            if current is None or handler is None:
                raise LookupError(f"không có handler cho job {kind}")
            with span(f"job.{kind}", job_id=job_id):
                handler(session, current)
            queue.complete(session, job_id)
            session.commit()
            outcome = "done"
        except Exception as exc:
            session.rollback()
            outcome = queue.fail(session, job_id, f"{type(exc).__name__}: {exc}")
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
