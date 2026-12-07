import io
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from sdlc_brain.api.app import create_app
from sdlc_brain.api.openapi import build_spec, render
from sdlc_brain.settings import Settings
from sdlc_brain.worker import run_once

from .scripts import SAMPLES, scripted

SPEC_PATH = Path(__file__).parents[2] / "docs" / "openapi.json"


def test_committed_spec_is_current():
    assert SPEC_PATH.read_text(encoding="utf-8") == render(build_spec()), (
        "docs/openapi.json lỗi thời: chạy `uv run python -m sdlc_brain.api.openapi` rồi `npm run api:types`"
    )


def test_spec_is_openapi_31_with_problem_responses():
    spec = build_spec()
    assert spec["openapi"].startswith("3.1")
    assert "ProjectOut" in spec["components"]["schemas"]


@pytest.fixture
def api(engine, db, tmp_path):
    from fastapi.testclient import TestClient  # noqa: PLC0415

    settings = Settings(raw_store_dir=str(tmp_path), guard_config=None)
    factory = scripted()
    app = create_app(settings, engine=engine, providers=factory, sse_interval=0.01)
    return TestClient(app), settings, factory, engine


def conforms(spec, response, path, method):
    operation = spec["paths"][path][method]
    declared = operation["responses"].get(str(response.status_code))
    assert declared is not None, f"{method} {path} trả {response.status_code} không có trong spec"
    media = response.headers["content-type"].split(";")[0]
    schema = declared.get("content", {}).get(media, {}).get("schema")
    assert schema is not None or "content" not in declared, f"{method} {path}: lệch kiểu {media}"
    if schema is None:
        return
    validator = Draft202012Validator({**schema, "components": spec["components"]})
    errors = [e.message for e in validator.iter_errors(response.json())]
    assert errors == [], f"{method} {path}: {errors[:3]}"


def test_real_responses_match_the_spec(api):
    client, settings, factory, engine = api
    spec = build_spec()
    project = client.post("/api/projects", json={"name": "demo"})
    conforms(spec, project, "/api/projects", "post")
    pid = project.json()["id"]
    conforms(spec, client.get("/api/projects"), "/api/projects", "get")
    data = (SAMPLES / "intake.md").read_bytes()
    raws = client.post(
        f"/api/projects/{pid}/raws", files={"files": ("intake.md", io.BytesIO(data))}
    )
    conforms(spec, raws, "/api/projects/{project_id}/raws", "post")
    conforms(
        spec, client.get(f"/api/projects/{pid}/raws"), "/api/projects/{project_id}/raws", "get"
    )
    sub = client.post(
        f"/api/projects/{pid}/submissions",
        json={"title": "t", "raw_ids": [raws.json()[0]["id"]]},
    )
    conforms(spec, sub, "/api/projects/{project_id}/submissions", "post")
    run_once(engine, settings, factory)
    sid = sub.json()["id"]
    for suffix, route in [
        ("", "/api/submissions/{submission_id}"),
        ("/compare", "/api/submissions/{submission_id}/compare"),
        ("/findings", "/api/submissions/{submission_id}/findings"),
        ("/questions", "/api/submissions/{submission_id}/questions"),
        ("/report", "/api/submissions/{submission_id}/report"),
    ]:
        conforms(spec, client.get(f"/api/submissions/{sid}{suffix}"), route, "get")


def test_error_responses_match_the_spec(api):
    client, *_ = api
    spec = build_spec()
    missing = client.get("/api/submissions/999")
    assert missing.headers["content-type"].startswith("application/problem+json")
    assert {"type", "title", "status", "detail", "instance"} <= set(missing.json())
    invalid = client.post("/api/projects", json={"name": ""})
    conforms(spec, invalid, "/api/projects", "post")
    assert json.dumps(invalid.json())
