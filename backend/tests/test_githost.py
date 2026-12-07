import json

import httpx
import pytest
from sqlalchemy import select

from sdlc_brain.db import models as tables
from sdlc_brain.githost import GitHostError, GitHubHost, GitLabHost, check_paths, host_for
from sdlc_brain.guard import GuardConfig
from sdlc_brain.services.mr import MergeRequestError, open_merge_request, sync_review
from sdlc_brain.services.process import process_submission
from sdlc_brain.settings import Settings

from .fakehost import FakeHost
from .scripts import scripted
from .test_process import setup  # noqa: F401


def recorder(routes):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else None
        calls.append((request.method, request.url.path, dict(request.url.params), body))
        for (method, suffix), reply in routes.items():
            if request.method == method and request.url.path.endswith(suffix):
                status, payload = reply if isinstance(reply, tuple) else (200, reply)
                return httpx.Response(status, json=payload)
        return httpx.Response(404, json={"message": "không có route"})

    return httpx.MockTransport(handler), calls


def test_gitlab_commit_uses_create_and_update_and_opens_mr():
    transport, calls = recorder(
        {
            ("GET", "/repository/branches/main"): {"commit": {"id": "base1"}},
            ("POST", "/repository/branches"): {"name": "kb-draft/s1"},
            ("GET", "/repository/tree"): [{"path": "kb/rules/RULE-0001.md", "type": "blob"}],
            ("POST", "/repository/commits"): {"id": "head1"},
            ("POST", "/merge_requests"): {"iid": 7, "web_url": "https://gl.test/mr/7"},
            ("GET", "/merge_requests/7"): {"state": "merged", "web_url": "https://gl.test/mr/7"},
        }
    )
    host = GitLabHost("https://gl.test", "grp/kb", "tok", "main", transport)
    assert host.create_branch("kb-draft/s1") == "base1"
    commit = host.commit_files(
        "kb-draft/s1", {"kb/rules/RULE-0001.md": "a", "kb/rules/RULE-0002.md": "b"}, "msg"
    )
    assert commit.sha == "head1" and commit.base_sha == "base1"
    actions = next(c[3] for c in calls if c[1].endswith("/repository/commits"))["actions"]
    assert {a["file_path"]: a["action"] for a in actions} == {
        "kb/rules/RULE-0001.md": "update",
        "kb/rules/RULE-0002.md": "create",
    }
    review = host.open_review("kb-draft/s1", "t", "d", ["gate-0"])
    assert review.number == 7 and host.review_state(7).state == "merged"
    assert "grp%2Fkb" in str(calls[0][1]) or "grp/kb" in str(calls[0][1])


def test_github_commit_builds_tree_and_pr():
    transport, calls = recorder(
        {
            ("GET", "/git/ref/heads/main"): {"object": {"sha": "b1"}},
            ("POST", "/git/refs"): {"ref": "x"},
            ("GET", "/git/ref/heads/kb-draft/s1"): {"object": {"sha": "b1"}},
            ("GET", "/git/commits/b1"): {"tree": {"sha": "t0"}},
            ("POST", "/git/trees"): {"sha": "t1"},
            ("POST", "/git/commits"): {"sha": "c1"},
            ("PATCH", "/git/refs/heads/kb-draft/s1"): {"ref": "x"},
            ("POST", "/pulls"): {"number": 3, "html_url": "https://gh.test/pull/3"},
            ("POST", "/issues/3/labels"): [],
            ("GET", "/pulls/3"): {"state": "closed", "merged": False, "html_url": "u"},
        }
    )
    host = GitHubHost("o/kb", "tok", "main", "https://api.test", transport)
    host.create_branch("kb-draft/s1")
    commit = host.commit_files("kb-draft/s1", {"kb/terms/TERM-x.md": "n"}, "m")
    assert commit.sha == "c1" and commit.base_sha == "b1"
    tree_call = next(c for c in calls if c[1].endswith("/git/trees"))
    assert tree_call[3]["base_tree"] == "t0"
    assert host.open_review("kb-draft/s1", "t", "d", ["gate-0"]).url.endswith("/pull/3")
    assert host.review_state(3).state == "closed"


def test_writes_outside_kb_are_refused():
    for bad in ["README.md", "kb/../.github/x.yml", "/etc/passwd", "src/kb/a.md"]:
        with pytest.raises(GitHostError):
            check_paths({bad: "x"})
    check_paths({"kb/rules/RULE-0001.md": "ok"})


def test_http_error_does_not_leak_token():
    transport, _ = recorder({})
    host = GitLabHost("https://gl.test", "grp/kb", "SECRET-TOKEN", "main", transport)
    with pytest.raises(GitHostError) as exc:
        host.create_branch("x")
    assert "SECRET-TOKEN" not in str(exc.value)


def test_host_for_needs_credential_env(monkeypatch):
    monkeypatch.delenv("KB_GIT_TOKEN", raising=False)
    settings = Settings()
    assert host_for("none", None, settings) is None
    with pytest.raises(GitHostError):
        host_for("gitlab", "grp/kb", settings)
    monkeypatch.setenv("KB_GIT_TOKEN", "t")
    assert host_for("github", "o/kb", settings) is not None


def run_to_pass(db, sub, hosts=None):
    process_submission(db, sub.id, Settings(guard_config=None), scripted(), GuardConfig(), hosts)
    db.commit()


def test_open_mr_commits_only_verified_files(db, setup):  # noqa: F811
    _, _, sub = setup
    run_to_pass(db, sub)
    host = FakeHost()
    open_merge_request(db, sub.id, host)
    db.commit()
    row = db.get(tables.Submission, sub.id)
    assert row.status == "mr_opened" and row.mr_url.endswith("/1") and row.branch == "kb-draft/s1"
    committed = host.branches["kb-draft/s1"]
    assert len(committed) == 9 and all(p.startswith("kb/") for p in committed)
    shas = {d.kb_id for d in db.execute(select(tables.DraftItem)).scalars()}
    assert {p.rsplit("/", 1)[1][:-3] for p in committed} == shas
    description = host.reviews[0][2]
    assert "`head456`" in description and "PASS_WITH_WARNINGS" in description
    assert host.reviews[0][3] == ["gate-0", "kb-draft"]


def test_open_mr_refused_when_not_passed_or_no_host(db, setup):  # noqa: F811
    _, _, sub = setup
    with pytest.raises(MergeRequestError):
        open_merge_request(db, sub.id, FakeHost())
    run_to_pass(db, sub)
    with pytest.raises(MergeRequestError):
        open_merge_request(db, sub.id, None)


def test_open_mr_detects_tampered_draft(db, setup):  # noqa: F811
    _, _, sub = setup
    run_to_pass(db, sub)
    draft = db.execute(select(tables.DraftItem)).scalars().first()
    draft.model_json = {**draft.model_json, "title": "bị sửa trong DB"}
    db.commit()
    with pytest.raises(MergeRequestError, match="đã đổi"):
        open_merge_request(db, sub.id, FakeHost())


def test_sync_marks_merged(db, setup):  # noqa: F811
    _, _, sub = setup
    run_to_pass(db, sub)
    host = FakeHost()
    open_merge_request(db, sub.id, host)
    host.state = "merged"
    assert sync_review(db, sub.id, host) == "merged"
    assert db.get(tables.Submission, sub.id).status == "merged"


def test_existing_kb_ids_avoid_collisions(db, setup):  # noqa: F811
    _, _, sub = setup
    host = FakeHost(existing=["kb/rules/RULE-0001.md", "kb/rules/RULE-0002.md"])
    run_to_pass(db, sub, hosts=lambda project: host)
    ids = {d.kb_id for d in db.execute(select(tables.DraftItem)).scalars()}
    assert (
        "RULE-0001" not in ids
        and "RULE-0002" not in ids
        and any(i.startswith("RULE-") for i in ids)
    )
