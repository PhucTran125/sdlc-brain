import json
import logging
import sys

from sqlalchemy import select

from sdlc_brain.db import models as tables
from sdlc_brain.db import queue
from sdlc_brain.logging_setup import JsonFormatter
from sdlc_brain.settings import Settings
from sdlc_brain.worker import run_once

from .scripts import scripted


def format_record(message, **extra):
    record = logging.LogRecord("t", logging.INFO, __file__, 1, message, (), None)
    record.__dict__.update(extra)
    return json.loads(JsonFormatter().format(record))


def test_log_never_contains_document_text_or_keys():
    out = format_record(
        "gọi model với khóa sk-ant-abcdef1234567890",
        text="Đơn trên 5 triệu phải duyệt",
        quote="nội dung nhạy cảm",
        api_key="sk-ant-zzzzzzzzzzzz",
        submission_id=7,
    )
    dumped = json.dumps(out, ensure_ascii=False)
    assert "5 triệu" not in dumped and "nhạy cảm" not in dumped and "abcdef1234567890" not in dumped
    assert out["submission_id"] == 7 and out["text"] == "[đã ẩn]"


def test_log_scrubs_bearer_in_exception():
    try:
        raise RuntimeError("Authorization: Bearer glpat-secretsecret1234")
    except RuntimeError:
        record = logging.LogRecord("t", logging.ERROR, __file__, 1, "lỗi", (), sys.exc_info())
    assert "secretsecret" not in JsonFormatter().format(record)


def test_worker_marks_unknown_job_dead_after_attempts(engine, db):
    settings = Settings(guard_config=None)
    queue.enqueue(db, "khong-ton-tai", {}, max_attempts=1)
    db.commit()
    assert run_once(engine, settings, scripted()) is True
    job = db.execute(select(tables.Job)).scalars().one()
    db.refresh(job)
    assert job.status == "dead" and "handler" in job.last_error


def test_worker_returns_false_when_idle(engine, db):
    assert run_once(engine, Settings(guard_config=None), scripted()) is False
