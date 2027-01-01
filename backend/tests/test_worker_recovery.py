import datetime as dt
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from sdlc_brain.api.app import create_app
from sdlc_brain.db import models as tables
from sdlc_brain.db import queue
from sdlc_brain.llm import ConfigError
from sdlc_brain.llm.fake import FakeProvider
from sdlc_brain.services.accounts import dev_account
from sdlc_brain.services.ingest import ingest_raw
from sdlc_brain.services.providers import Providers
from sdlc_brain.services.submissions import create_submission
from sdlc_brain.settings import Settings
from sdlc_brain.store import LocalRawStore
from sdlc_brain.worker import run_once

from .scripts import SAMPLES, scripted

SECRET_TEXT = "nội dung tài liệu mật"


@pytest.fixture
def sub(db, tmp_path):
    project = tables.Project(name="demo")
    db.add(project)
    db.commit()
    raw = ingest_raw(
        db,
        LocalRawStore(tmp_path),
        project_id=project.id,
        name="intake.md",
        data=(SAMPLES / "intake.md").read_bytes(),
        user=dev_account(db, "ba1"),
        max_bytes=1024 * 1024,
    )
    row = create_submission(
        db, project_id=project.id, raw_ids=[raw.id], title="Lô", user=dev_account(db, "ba1")
    )
    db.commit()
    return row


def settings(**values):
    return Settings(guard_config=None, **values)


def crashing(meter):
    def boom(request):
        raise RuntimeError(SECRET_TEXT)

    return Providers(FakeProvider(boom), None)


def skip_backoff(db):
    db.execute(update(tables.Job).values(run_after=dt.datetime.now(dt.UTC)))
    db.commit()


def reload(db, sub):
    db.expire_all()
    return db.get(tables.Submission, sub.id)


def test_submission_shows_error_once_its_job_is_dead(engine, db, sub):
    for _ in range(3):
        assert reload(db, sub).status != "error"
        run_once(engine, settings(), crashing)
        skip_backoff(db)
    row = reload(db, sub)
    assert row.status == "error" and "RuntimeError" in row.error
    assert SECRET_TEXT not in row.error


def test_submission_can_be_retried_after_a_dead_job(engine, db, sub):
    for _ in range(3):
        run_once(engine, settings(), crashing)
        skip_backoff(db)
    client = TestClient(create_app(settings(), engine=engine, providers=scripted()))
    assert client.post(f"/api/submissions/{sub.id}/retry").status_code == 200
    run_once(engine, settings(), scripted())
    assert reload(db, sub).status == "warned"


def test_bad_llm_config_is_reported_at_once(engine, db, sub):
    def misconfigured(meter):
        raise ConfigError("chưa gán profile cho vai trò extractor")

    run_once(engine, settings(), misconfigured)
    row = reload(db, sub)
    assert row.status == "error" and "extractor" in row.error


def test_submission_shows_error_when_worker_keeps_dying(engine, db, sub):
    db.execute(update(tables.Job).values(max_attempts=1))
    queue.claim(db, "worker-chet")
    db.execute(
        update(tables.Job).values(locked_at=dt.datetime.now(dt.UTC) - dt.timedelta(seconds=1000))
    )
    db.commit()
    run_once(engine, settings(), scripted())
    assert reload(db, sub).status == "error"


def test_running_job_stays_owned_past_the_visibility_timeout(engine, db):
    queue.enqueue(db, "cham", {})
    db.commit()
    stolen = []

    def slow(session, job):
        time.sleep(2.2)
        with Session(engine) as other:
            stolen.append(queue.claim(other, "w2", 1))

    run_once(engine, settings(job_visibility_seconds=1), scripted(), extra={"cham": slow})
    assert stolen == [None]
    assert db.execute(select(tables.Job.status)).scalar_one() == "done"


def test_results_are_dropped_when_the_job_was_taken_over(engine, db):
    queue.enqueue(db, "cham", {})
    db.commit()

    def overtaken(session, job):
        session.add(tables.Project(name="kết quả cũ"))
        with Session(engine) as other:
            other.execute(update(tables.Job).values(attempts=tables.Job.attempts + 1))
            other.commit()

    run_once(engine, settings(), scripted(), extra={"cham": overtaken})
    assert db.execute(select(tables.Project)).first() is None
    assert db.execute(select(tables.Job.status)).scalar_one() == "running"
