import io

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from sdlc_brain.api.app import create_app
from sdlc_brain.api.openapi import build_spec
from sdlc_brain.db import models as tables
from sdlc_brain.settings import Settings
from sdlc_brain.worker import run_once

from .scripts import SAMPLES, scripted

NOTE = (SAMPLES / "intake.md").read_bytes()
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "khong-duoc-dung")
    config = tmp_path / "llm.yaml"
    config.write_text(
        "profiles:\n  claude:\n    adapter: anthropic\n    model: claude-x\n"
        "    api_key_env: ANTHROPIC_API_KEY\nroles:\n  extractor: claude\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("KB_LLM_CONFIG", str(config))
    return Settings(raw_store_dir=str(tmp_path / "raw"), guard_config=None)


@pytest.fixture
def client(engine, db, settings):
    return TestClient(create_app(settings, engine=engine))


def upload(client, name="intake.md", data=NOTE):
    pid = client.post("/api/projects", json={"name": "demo"}).json()["id"]
    raws = client.post(f"/api/projects/{pid}/raws", files={"files": (name, io.BytesIO(data))})
    assert raws.status_code == 201
    return pid, raws.json()[0]


def count(db, table):
    return db.scalar(select(func.count()).select_from(table))


def test_batch_is_refused_before_anything_is_saved(client, db):
    pid, raw = upload(client)
    reply = client.post(
        f"/api/projects/{pid}/submissions", json={"title": "Lô", "raw_ids": [raw["id"]]}
    )
    assert reply.status_code == 409 and reply.json()["code"] == "ai_not_ready"
    assert count(db, tables.Submission) == 0 and count(db, tables.Job) == 0


@pytest.mark.parametrize(
    "status,action,body",
    [("needs_ba", "answers", {"answers": {"Q-0001": "Trước thuế"}}), ("error", "retry", None)],
)
def test_existing_batch_can_be_read_but_not_run_again(client, db, status, action, body):
    pid, _ = upload(client)
    db.add(tables.Submission(project_id=pid, title="cũ", status=status, created_by="an"))
    db.commit()
    reply = client.post(f"/api/submissions/1/{action}", json=body)
    assert reply.status_code == 409 and reply.json()["code"] == "ai_not_ready"
    assert client.get("/api/submissions/1").json()["status"] == status
    assert count(db, tables.Job) == 0


def test_reading_and_adding_documents_still_work(client):
    pid, raw = upload(client)
    assert raw["parse_status"] == "ok"
    note = client.post(
        f"/api/projects/{pid}/notes", json={"title": "ghi chú", "text": "- Đơn cần duyệt trước\n"}
    )
    assert note.status_code == 201
    assert len(client.get(f"/api/projects/{pid}/raws").json()) == 2


def test_picture_is_kept_with_a_reason_when_nothing_can_read_it(client):
    _, raw = upload(client, "anh.png", PNG)
    assert raw["parse_status"] == "failed" and "ảnh" in raw["parse_error"]


def test_worker_never_calls_a_model_even_with_a_key_and_a_config_file(engine, client, db, settings):
    from sdlc_brain.db import queue  # noqa: PLC0415
    from sdlc_brain.services.providers import worker_factory  # noqa: PLC0415

    pid, _ = upload(client)
    db.add(tables.Submission(project_id=pid, title="cũ", status="queued", created_by="an"))
    queue.enqueue(db, "process", {"submission_id": 1})
    db.commit()
    assert run_once(engine, settings, worker_factory(settings)) is True
    db.expire_all()
    sub = db.get(tables.Submission, 1)
    assert sub.status == "error" and "agent" in sub.error


def test_ai_mode_tells_demo_from_nothing(engine, client, settings):
    assert client.get("/api/auth/me").json()["ai_mode"] == "none"
    demo = TestClient(create_app(settings, engine=engine, providers=scripted()))
    assert demo.get("/api/auth/me").json()["ai_mode"] == "demo"


def test_shared_ai_endpoints_are_gone():
    assert not [p for p in build_spec()["paths"] if p.startswith("/api/llm")]
