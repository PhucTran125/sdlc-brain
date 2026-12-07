import datetime as dt
import threading

from sqlalchemy import select, update
from sqlalchemy.orm import sessionmaker

from sdlc_brain.db import queue
from sdlc_brain.db.models import Job


def test_enqueue_claim_complete(db):
    job_id = queue.enqueue(db, "process", {"submission_id": 1})
    db.commit()
    job = queue.claim(db, "w1")
    assert job is not None and job.id == job_id and job.attempts == 1 and job.status == "running"
    queue.complete(db, job.id)
    db.commit()
    assert db.get(Job, job_id).status == "done"
    assert queue.claim(db, "w1") is None


def test_delayed_job_not_claimed_early(db):
    queue.enqueue(db, "process", {}, delay_seconds=3600)
    db.commit()
    assert queue.claim(db, "w1") is None


def test_failure_backs_off_then_dies(db):
    job_id = queue.enqueue(db, "process", {}, max_attempts=2)
    db.commit()
    queue.claim(db, "w")
    assert queue.fail(db, job_id, "lỗi 1") == "queued"
    db.commit()
    assert queue.claim(db, "w") is None
    db.execute(update(Job).values(run_after=dt.datetime.now(dt.UTC)))
    db.commit()
    queue.claim(db, "w")
    assert queue.fail(db, job_id, "lỗi 2") == "dead"
    db.commit()
    assert db.get(Job, job_id).last_error == "lỗi 2"


def test_stale_running_job_is_reclaimed(db):
    job_id = queue.enqueue(db, "process", {})
    db.commit()
    queue.claim(db, "dead-worker")
    db.execute(update(Job).values(locked_at=dt.datetime.now(dt.UTC) - dt.timedelta(seconds=1000)))
    db.commit()
    again = queue.claim(db, "w2", visibility_seconds=600)
    assert again is not None and again.id == job_id and again.locked_by == "w2"


def test_two_workers_never_claim_same_job(engine, db):
    for _ in range(20):
        queue.enqueue(db, "process", {})
    db.commit()
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    claimed: list[int] = []
    lock = threading.Lock()

    def work(name):
        while True:
            with factory() as session:
                job = queue.claim(session, name)
                session.commit()
                if job is None:
                    return
                with lock:
                    claimed.append(job.id)

    threads = [threading.Thread(target=work, args=(f"w{i}",)) for i in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(claimed) == sorted(set(claimed)) and len(claimed) == 20
    assert db.execute(select(Job).where(Job.status == "queued")).first() is None
