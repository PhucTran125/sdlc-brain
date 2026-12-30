import io
import json

import pytest
from fastapi.testclient import TestClient

from sdlc_brain.api.app import create_app
from sdlc_brain.api.auth import sign, verify
from sdlc_brain.settings import Settings
from sdlc_brain.worker import run_once

from .fakehost import FakeHost
from .scripts import SAMPLES, scripted

NOTE = (SAMPLES / "intake.md").read_bytes()


@pytest.fixture
def env(engine, db, tmp_path):
    settings = Settings(raw_store_dir=str(tmp_path / "raw"), guard_config=None, dev_user="ba1")
    factory = scripted()
    app = create_app(settings, engine=engine, providers=factory, sse_interval=0.01)
    return TestClient(app), settings, factory, engine


def make_project(client):
    resp = client.post("/api/projects", json={"name": "demo"})
    assert resp.status_code == 201
    return resp.json()["id"]


def upload(client, pid, name="intake.md", data=NOTE):
    return client.post(f"/api/projects/{pid}/raws", files={"files": (name, io.BytesIO(data))})


def submit(client, pid, raw_ids):
    return client.post(
        f"/api/projects/{pid}/submissions", json={"title": "Duyệt đơn", "raw_ids": raw_ids}
    )


def test_full_flow_upload_to_compare(env):
    client, settings, factory, engine = env
    pid = make_project(client)
    raws = upload(client, pid)
    assert raws.status_code == 201 and raws.json()[0]["parse_status"] == "ok"
    sub = submit(client, pid, [raws.json()[0]["id"]]).json()
    assert sub["status"] == "queued"
    assert run_once(engine, settings, factory, cfg=None) is True
    done = client.get(f"/api/submissions/{sub['id']}").json()
    assert done["status"] == "warned" and done["verdict"] == "PASS_WITH_WARNINGS"
    compare = client.get(f"/api/submissions/{sub['id']}/compare").json()
    assert compare["round"] == 1 and len(compare["items"]) == 9
    segment_ids = {s["id"] for r in compare["raws"] for s in r["segments"]}
    sources = [src for item in compare["items"] for src in item["sources"]]
    assert sources and all(src["segment_id"] in segment_ids for src in sources)
    assert client.get(f"/api/submissions/{sub['id']}/findings").status_code == 200
    assert len(client.get(f"/api/submissions/{sub['id']}/questions").json()) == 1


def test_events_stream_ends_on_terminal_status(env):
    client, settings, factory, engine = env
    pid = make_project(client)
    rid = upload(client, pid).json()[0]["id"]
    sub = submit(client, pid, [rid]).json()
    run_once(engine, settings, factory)
    with client.stream("GET", f"/api/submissions/{sub['id']}/events") as resp:
        assert resp.headers["content-type"].startswith("text/event-stream")
        payload = "".join(resp.iter_text())
    assert json.loads(payload.split("data: ")[1])["status"] == "warned"


def test_errors_are_problem_json(env):
    client, *_ = env
    resp = client.get("/api/submissions/999")
    assert resp.status_code == 404
    assert resp.headers["content-type"].startswith("application/problem+json")
    assert resp.json()["status"] == 404 and resp.json()["instance"] == "/api/submissions/999"
    invalid = client.post("/api/projects", json={"name": ""})
    assert invalid.status_code == 422 and invalid.json()["errors"]


def test_upload_rejections(env):
    client, *_ = env
    pid = make_project(client)
    assert upload(client, pid, "x.exe", b"MZ\x00\x01").status_code == 400
    assert upload(client, pid, "a.md", b"\xff\xfeabc").json()["code"] == "encoding"
    small = Settings(max_upload_bytes=10)
    client.app.state.settings = small
    too_big = upload(client, pid, "b.md", b"x" * 50)
    assert too_big.status_code == 413 and too_big.json()["code"] == "too_large"


def test_origin_check_blocks_cross_site_writes(env):
    client, *_ = env
    resp = client.post("/api/projects", json={"name": "x"}, headers={"origin": "https://evil.test"})
    assert resp.status_code == 403


def test_paste_note_and_dedupe(env):
    client, *_ = env
    pid = make_project(client)
    body = {"title": "ghi chú", "text": "# Ghi chú\n\n- [R] Đơn trên 5 triệu thì phải duyệt\n"}
    first = client.post(f"/api/projects/{pid}/notes", json=body).json()
    second = client.post(f"/api/projects/{pid}/notes", json=body).json()
    assert first["kind"] == "note" and first["source_rank"] == 1 and first["id"] == second["id"]


def test_answer_endpoint_conflicts_when_not_waiting(env):
    client, *_ = env
    pid = make_project(client)
    rid = upload(client, pid).json()[0]["id"]
    sub = submit(client, pid, [rid]).json()
    resp = client.post(f"/api/submissions/{sub['id']}/answers", json={"answers": {"Q-0001": "x"}})
    assert resp.status_code == 409


def test_health_and_openapi(env):
    client, *_ = env
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/readyz").json() == {"status": "ready"}
    spec = client.get("/openapi.json").json()
    assert spec["openapi"].startswith("3.1")
    assert "/api/projects/{project_id}/raws" in spec["paths"]


def test_oauth_mode_requires_signed_cookie(engine, db, tmp_path):
    settings = Settings(
        raw_store_dir=str(tmp_path),
        guard_config=None,
        auth_mode="oauth",
        session_key="k" * 32,
        secret_key="s" * 40,
        oauth_client_id="cid",
        oauth_client_secret="secret",
        public_url="https://kb.example.com",
        admins=["an"],
    )
    client = TestClient(create_app(settings, engine=engine, providers=scripted()))
    assert client.get("/api/projects").status_code == 401
    client.cookies.set("kb_session", sign("an", "k" * 32))
    assert client.get("/api/projects").status_code == 200
    client.cookies.set("kb_session", sign("an", "wrong-key"))
    assert client.get("/api/projects").status_code == 401


def test_signed_session_expires_and_rejects_tamper():
    token = sign("an", "key", now=1000)
    assert verify(token, "key", now=1000 + 60) == "an"
    assert verify(token, "key", now=1000 + 10**6) is None
    assert verify(token[:-2] + "00", "key", now=1000) is None
    assert verify("không-hợp-lệ", "key") is None


def test_merge_request_flow_through_api(env):
    client, settings, factory, engine = env
    host = FakeHost()
    client.app.state.hosts = lambda project: host
    pid = make_project(client)
    rid = upload(client, pid).json()[0]["id"]
    sub = submit(client, pid, [rid]).json()
    run_once(engine, settings, factory)
    assert client.post(f"/api/submissions/{sub['id']}/merge-request").status_code == 409
    git = client.put(f"/api/projects/{pid}/git", json={"git_host": "gitlab", "git_project": "g/kb"})
    assert git.status_code == 200
    assert client.post(f"/api/submissions/{sub['id']}/merge-request").status_code == 202
    run_once(engine, settings, factory, hosts=lambda project: host)
    opened = client.get(f"/api/submissions/{sub['id']}").json()
    assert opened["status"] == "mr_opened" and opened["mr_url"]
    host.state = "merged"
    assert client.post(f"/api/submissions/{sub['id']}/sync-review").json()["status"] == "merged"


def test_git_config_requires_project_name(env):
    client, *_ = env
    pid = make_project(client)
    resp = client.put(f"/api/projects/{pid}/git", json={"git_host": "github"})
    assert resp.status_code == 422


def test_project_detail_returns_name_and_saved_git_config(env):
    client, *_ = env
    pid = make_project(client)
    fresh = client.get(f"/api/projects/{pid}").json()
    assert (fresh["name"], fresh["git_host"], fresh["git_project"]) == ("demo", "none", None)
    client.put(f"/api/projects/{pid}/git", json={"git_host": "github", "git_project": "g/kb"})
    saved = client.get(f"/api/projects/{pid}").json()
    assert (saved["git_host"], saved["git_project"]) == ("github", "g/kb")
    assert client.get("/api/projects/999999").status_code == 404


def test_each_project_numbers_its_own_segments(env):
    client, *_ = env
    seen = []
    for _ in range(2):
        pid = make_project(client)
        raws = upload(client, pid)
        assert raws.status_code == 201
        sub = submit(client, pid, [raws.json()[0]["id"]]).json()
        [source] = client.get(f"/api/submissions/{sub['id']}/compare").json()["raws"]
        seen.append([s["id"] for s in source["segments"]])
    assert seen[0] == seen[1] and seen[0][0] == "S-0001"
