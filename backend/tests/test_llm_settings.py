import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from sdlc_brain.api.app import create_app
from sdlc_brain.api.auth import COOKIE, sign
from sdlc_brain.db import models as tables
from sdlc_brain.guard import GuardConfig
from sdlc_brain.llm import FakeProvider, LLMError, Meter
from sdlc_brain.llm.profile import Profile
from sdlc_brain.services.llm_settings import effective_config
from sdlc_brain.services.llm_status import TTL_SECONDS, AgentStatus, StatusCache
from sdlc_brain.services.providers import config_factory
from sdlc_brain.services.qualify import run_qualification
from sdlc_brain.settings import Settings
from sdlc_brain.vault import VaultError, seal, unseal
from sdlc_brain.worker import run_once

from .scripts import scripted

SECRET = "s" * 40
KEY = "sk-test-0123456789abcdef"
CONFIG = Path(__file__).parents[2] / "config" / "llm.yaml"
BODY = {
    "adapter": "openai_compatible",
    "model": "qwen3:14b",
    "base_url": "http://localhost:11434/v1",
    "data_leaves_premises": False,
    "structured_output": "native_schema",
}


def make_settings(tmp_path, **extra):
    return Settings(
        raw_store_dir=str(tmp_path / "raw"),
        guard_config=None,
        llm_config=str(CONFIG),
        secret_key=SECRET,
        dev_user="ba1",
        **extra,
    )


@pytest.fixture
def env(engine, db, tmp_path):
    settings = make_settings(tmp_path)
    holder = {"build": None}

    def build(profile, config=None):
        return holder["build"](profile, config)

    app = create_app(settings, engine=engine, providers=scripted(), build=build)
    return TestClient(app), settings, holder, engine


def test_vault_roundtrip_and_failures():
    token = seal(KEY, SECRET)
    assert KEY not in token and unseal(token, SECRET) == KEY
    with pytest.raises(VaultError):
        unseal(token, "x" * 40)
    with pytest.raises(VaultError):
        seal(KEY, "ngắn")
    with pytest.raises(VaultError):
        seal(KEY, None)


def test_file_config_is_shown_until_imported(env):
    client, *_ = env
    first = client.get("/api/llm").json()
    assert first["source"] == "file" and {p["name"] for p in first["profiles"]} == set()
    assert first["extractor"] == "claude-sonnet" and first["guard_llm"] == "claude-opus"
    imported = client.post("/api/llm/import").json()
    assert imported["source"] == "db" and len(imported["profiles"]) >= 3
    assert imported["extractor"] == "claude-sonnet"
    assert client.post("/api/llm/import").status_code == 409


def test_key_is_encrypted_and_never_returned(env, db):
    client, *_ = env
    client.post("/api/llm/import")
    created = client.post("/api/llm/profiles", json={**BODY, "name": "mine", "api_key": KEY})
    assert created.status_code == 201
    assert KEY not in created.text and created.json()["key"] == "stored"
    assert created.json()["key_hint"] == "…cdef"
    assert KEY not in client.get("/api/llm").text
    row = db.get(tables.LlmProfileRow, "mine")
    assert row.api_key_sealed and KEY not in row.api_key_sealed
    kept = client.put("/api/llm/profiles/mine", json={**BODY, "model": "other"})
    assert kept.json()["key"] == "stored" and kept.json()["model"] == "other"
    cleared = client.put("/api/llm/profiles/mine", json={**BODY, "clear_key": True})
    assert cleared.json()["key"] == "none"
    audit = db.execute(select(tables.AuditEvent)).scalars().all()
    assert audit and all(KEY not in json.dumps(a.detail) for a in audit)


def test_storing_key_needs_secret(engine, db, tmp_path):
    settings = Settings(
        raw_store_dir=str(tmp_path), guard_config=None, llm_config=str(CONFIG), dev_user="ba1"
    )
    client = TestClient(create_app(settings, engine=engine, providers=scripted()))
    client.post("/api/llm/import")
    resp = client.post("/api/llm/profiles", json={**BODY, "name": "mine", "api_key": KEY})
    assert resp.status_code == 422 and "KB_SECRET_KEY" in resp.json()["detail"]
    assert client.get("/api/llm").json()["can_store_keys"] is False


def test_first_profile_can_be_added_without_importing_the_file(env):
    client, *_ = env
    assert client.post("/api/llm/profiles", json={**BODY, "name": "mine"}).status_code == 201
    shown = client.get("/api/llm").json()
    assert shown["source"] == "db" and [p["name"] for p in shown["profiles"]] == ["mine"]
    assert shown["extractor"] is None
    roles = client.put("/api/llm/roles", json={"extractor": "mine", "guard_llm": None})
    assert roles.status_code == 200 and roles.json()["extractor"] == "mine"


def test_connection_failure_in_container_suggests_host_docker_internal(env, tmp_path, engine):
    settings = make_settings(tmp_path, in_container=True)
    holder = {}
    app = create_app(
        settings, engine=engine, providers=scripted(), build=lambda p, c=None: holder["b"](p, c)
    )
    client = TestClient(app)
    client.post("/api/llm/profiles", json={**BODY, "name": "mine"})

    def refuse(profile, config):
        raise LLMError("lỗi kết nối tới http://localhost:11434/v1: Connection refused")

    holder["b"] = refuse
    result = client.post("/api/llm/profiles/mine/test").json()
    assert result["ok"] is False and "host.docker.internal" in result["error"]
    assert client.get("/api/llm").json()["in_container"] is True


def test_profile_validation(env):
    client, *_ = env
    client.post("/api/llm/import")
    assert client.post("/api/llm/profiles", json={**BODY, "name": "Bad Name"}).status_code == 422
    no_url = {**BODY, "name": "x", "base_url": None}
    assert client.post("/api/llm/profiles", json=no_url).status_code == 422
    assert (
        client.post("/api/llm/profiles", json={**BODY, "name": "claude-sonnet"}).status_code == 409
    )
    assert client.put("/api/llm/profiles/none", json=BODY).status_code == 404


def test_roles_and_delete_rules(env):
    client, *_ = env
    client.post("/api/llm/import")
    client.post("/api/llm/profiles", json={**BODY, "name": "mine"})
    assert client.delete("/api/llm/profiles/claude-sonnet").status_code == 409
    bad = client.put("/api/llm/roles", json={"extractor": "ghost", "guard_llm": None})
    assert bad.status_code == 422
    cloud = client.put("/api/llm/roles", json={"extractor": "claude-sonnet", "local_only": True})
    assert cloud.status_code == 422
    ok = client.put(
        "/api/llm/roles", json={"extractor": "mine", "guard_llm": "mine", "local_only": True}
    )
    assert ok.status_code == 200 and ok.json()["local_only"] is True
    assert client.delete("/api/llm/profiles/mine").status_code == 409
    assert client.delete("/api/llm/profiles/claude-opus").status_code == 204


def test_only_admins_can_change_in_oauth_mode(engine, db, tmp_path):
    settings = make_settings(
        tmp_path,
        auth_mode="oauth",
        session_key="k" * 32,
        admins=["boss"],
        allowed_users=["staff"],
        oauth_client_id="cid",
        oauth_client_secret="secret",
        public_url="https://kb.example.com",
    )
    client = TestClient(create_app(settings, engine=engine, providers=scripted()))
    client.cookies.set(COOKIE, sign("staff", "k" * 32))
    assert client.post("/api/llm/import").status_code == 403
    assert client.get("/api/llm").json()["is_admin"] is False
    client.cookies.set(COOKIE, sign("boss", "k" * 32))
    assert client.post("/api/llm/import").status_code == 200
    assert client.get("/api/llm").json()["is_admin"] is True


def test_connection_test_reports_ok_and_structured(env):
    client, _, holder, _ = env
    client.post("/api/llm/import")
    client.post("/api/llm/profiles", json={**BODY, "name": "mine", "api_key": KEY})
    holder["build"] = lambda profile, config: FakeProvider(
        lambda request: '{"ok": true}', profile=profile
    )
    result = client.post("/api/llm/profiles/mine/test").json()
    assert result["ok"] is True and result["structured_ok"] is True and result["error"] is None
    holder["build"] = lambda profile, config: FakeProvider(
        lambda request: "không phải json", profile=profile
    )
    weak = client.post("/api/llm/profiles/mine/test").json()
    assert weak["ok"] is True and weak["structured_ok"] is False and weak["error"]


def test_connection_test_hides_key_in_errors(env):
    client, _, holder, _ = env
    client.post("/api/llm/import")
    client.post("/api/llm/profiles", json={**BODY, "name": "mine", "api_key": KEY})

    def build(profile, config):
        raise LLMError(f"401 Unauthorized với khóa {profile.api_key}")

    holder["build"] = build
    result = client.post("/api/llm/profiles/mine/test").json()
    assert result["ok"] is False and KEY not in json.dumps(result) and "***" in result["error"]
    assert client.post("/api/llm/profiles/ghost/test").status_code == 404


def test_factory_uses_db_profile_with_stored_key(env, db, engine):
    client, settings, *_ = env
    client.post("/api/llm/import")
    client.post(
        "/api/llm/profiles",
        json={**BODY, "name": "mine", "api_key": KEY, "api_key_env": None},
    )
    client.put("/api/llm/roles", json={"extractor": "mine", "guard_llm": "mine"})
    providers = config_factory(settings, engine)(Meter(budget_usd=1))
    assert providers.extractor.profile.name == "mine"
    assert providers.extractor.profile.api_key == KEY
    assert KEY not in repr(providers.extractor.profile)
    config, source = effective_config(db, settings)
    assert source == "db" and config.roles["guard_llm"] == "mine"


def test_factory_without_extractor_role_fails_clearly(env, engine):
    client, settings, *_ = env
    client.post("/api/llm/import")
    client.put("/api/llm/roles", json={"extractor": None, "guard_llm": None})
    with pytest.raises(LLMError, match="extractor"):
        config_factory(settings, engine)(Meter(budget_usd=1))


def test_qualify_requires_real_mode_and_guard_role(env, tmp_path, engine, db):
    client, settings, holder, _ = env
    assert client.post("/api/llm/qualify").status_code == 202
    assert client.post("/api/llm/qualify").status_code == 409
    demo = Settings(
        raw_store_dir=str(tmp_path), guard_config=None, llm_config=str(CONFIG), demo_replay="x"
    )
    other = TestClient(create_app(demo, engine=engine, providers=scripted()))
    assert other.post("/api/llm/qualify").status_code == 409


def test_qualify_without_guard_role_is_rejected(env):
    client, *_ = env
    client.post("/api/llm/import")
    client.put("/api/llm/roles", json={"extractor": "claude-sonnet", "guard_llm": None})
    assert client.post("/api/llm/qualify").status_code == 422


def test_qualify_job_records_shadow_for_non_measured_model(env, db, engine):
    client, settings, holder, _ = env
    client.post("/api/llm/import")
    row = run_qualification(
        db,
        settings,
        GuardConfig(),
        lambda profile, config: FakeProvider(lambda r: '{"findings": []}', profile=profile),
    )
    db.commit()
    assert row.profile == "claude-opus" and row.state == "shadow"
    shown = client.get("/api/llm").json()["qualifications"]
    assert shown and shown[0]["profile"] == "claude-opus"


def test_worker_runs_qualify_job(env, db, engine, monkeypatch):
    client, settings, holder, _ = env
    client.post("/api/llm/import")
    client.post("/api/llm/qualify")
    seen = {}
    monkeypatch.setattr(
        "sdlc_brain.worker.runner.run_qualification",
        lambda session, s, cfg: seen.setdefault("done", True),
    )
    assert run_once(engine, settings, scripted(), cfg=GuardConfig()) is True
    assert seen == {"done": True}
    assert client.get("/api/llm").json()["qualify_pending"] is False


def test_profile_repr_hides_key():
    profile = Profile(adapter="anthropic", model="m", api_key=KEY)
    assert KEY not in repr(profile) and KEY not in json.dumps(profile.model_dump())


class PingFake(FakeProvider):
    def __init__(self, profile, fail=None, counter=None):
        super().__init__(lambda request: "ok", profile=profile)
        self.fail, self.counter = fail, counter

    def ping(self):
        if self.counter is not None:
            self.counter.append(self.profile.name)
        if self.fail:
            raise LLMError(self.fail)


def test_status_reports_connected_agents_with_roles(env):
    client, _, holder, _ = env
    holder["build"] = lambda profile, config: PingFake(profile)
    client.post("/api/llm/import")
    body = client.get("/api/llm/status").json()
    assert body["demo_mode"] is False
    assert body["agents"] and all(a["state"] == "connected" for a in body["agents"])
    roles = {r for a in body["agents"] for r in a["roles"]}
    assert roles == {"extractor", "guard_llm"}


def test_status_failure_masks_key_and_is_cached(env):
    client, _, holder, _ = env
    client.post("/api/llm/import")
    client.post("/api/llm/profiles", json={**BODY, "name": "mine", "api_key": KEY})
    client.put("/api/llm/roles", json={"extractor": "mine", "guard_llm": "mine"})
    calls = []
    holder["build"] = lambda profile, config: PingFake(
        profile, fail=f"401 với khóa {profile.api_key}", counter=calls
    )
    first = client.get("/api/llm/status").json()
    agent = first["agents"][0]
    assert agent["state"] == "failed" and agent["roles"] == ["extractor", "guard_llm"]
    assert KEY not in json.dumps(first) and "***" in agent["error"]
    client.get("/api/llm/status")
    assert calls == ["mine"]


def test_status_demo_mode_skips_probes(engine, db, tmp_path):
    settings = make_settings(tmp_path, demo_replay=str(tmp_path / "demo"))

    def build(profile, config=None):
        raise AssertionError("không được gọi AI thật ở chế độ demo")

    client = TestClient(create_app(settings, engine=engine, providers=scripted(), build=build))
    assert client.get("/api/llm/status").json() == {"demo_mode": True, "agents": []}


def test_status_cache_expires_after_ttl():
    now = [100.0]
    cache = StatusCache(clock=lambda: now[0])
    item = AgentStatus("p", "m", ["extractor"], "connected", None, 3)
    cache.put("k", item)
    assert cache.get("k") is item
    now[0] += TTL_SECONDS + 1
    assert cache.get("k") is None


def test_status_cache_cleared_after_config_change(env):
    client, _, holder, _ = env
    client.post("/api/llm/import")
    calls = []
    holder["build"] = lambda profile, config: PingFake(profile, counter=calls)
    client.get("/api/llm/status")
    n = len(calls)
    client.get("/api/llm/status")
    assert len(calls) == n
    client.post("/api/llm/profiles", json={**BODY, "name": "mine", "api_key": KEY})
    client.get("/api/llm/status")
    assert len(calls) > n
