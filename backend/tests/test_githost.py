import json

import httpx
import pytest
from sqlalchemy import select

from sdlc_brain.db import models as tables
from sdlc_brain.githost import GitHostError, GitHubHost, GitLabHost, check_paths
from sdlc_brain.guard import GuardConfig
from sdlc_brain.services.accounts import dev_account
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


GITLAB = {
    ("GET", "/repository/branches/main"): {"commit": {"id": "base1"}},
    ("GET", "/repository/tree"): [{"path": "kb/rules/RULE-0001.md", "type": "blob"}],
    ("POST", "/repository/commits"): {"id": "head1", "parent_ids": ["base1"]},
    ("POST", "/merge_requests"): {"iid": 7, "web_url": "https://gl.test/mr/7"},
    ("GET", "/merge_requests/7"): {"state": "merged", "web_url": "https://gl.test/mr/7"},
    ("PUT", "/merge_requests/7"): {},
}


def gitlab(routes):
    transport, calls = recorder(routes)
    return GitLabHost("https://gl.test", "grp/kb", "tok", "main", transport), calls


def test_gitlab_makes_branch_and_commit_in_one_call_from_the_checked_base():
    host, calls = gitlab(GITLAB)
    base = host.snapshot()
    assert base.sha == "base1" and base.paths == ["kb/rules/RULE-0001.md"]
    commit = host.propose("kb-draft/s1-ab", base.sha, {"kb/rules/RULE-0002.md": "b"}, "msg")
    assert commit.sha == "head1"
    writes = [c for c in calls if c[0] == "POST"]
    assert len(writes) == 1
    sent = writes[0][3]
    assert (sent["branch"], sent["start_sha"]) == ("kb-draft/s1-ab", "base1")
    assert sent["actions"] == [
        {"action": "create", "file_path": "kb/rules/RULE-0002.md", "content": "b"}
    ]
    review = host.open_review("kb-draft/s1-ab", "t", "d", ["gate-0"])
    assert review.number == 7 and host.review_state(7).state == "merged"
    host.close_review(7)
    assert calls[-1][0] == "PUT" and calls[-1][3] == {"state_event": "close"}


def test_gitlab_refuses_a_commit_that_sits_on_someone_elses_work():
    commits = ("POST", "/repository/commits")
    host, _ = gitlab(GITLAB | {commits: {"id": "head1", "parent_ids": ["ai-do"]}})
    with pytest.raises(GitHostError, match="bản đã kiểm"):
        host.propose("kb-draft/s1-ab", "base1", {"kb/rules/RULE-0002.md": "b"}, "msg")


def test_new_repo_without_a_kb_folder_is_empty_not_broken():
    host, _ = gitlab(
        GITLAB | {("GET", "/repository/tree"): (404, {"message": "404 Tree Not Found"})}
    )
    assert host.list_files("kb") == [] and host.snapshot().paths == []


def test_missing_repo_is_still_an_error():
    host, _ = gitlab({})
    with pytest.raises(GitHostError) as exc:
        host.list_files("kb")
    assert exc.value.status == 404


def test_github_points_a_new_branch_at_a_finished_commit():
    transport, calls = recorder(
        {
            ("GET", "/git/ref/heads/main"): {"object": {"sha": "b1"}},
            ("GET", "/git/trees/b1"): {"tree": [{"path": "kb/terms/TERM-a.md", "type": "blob"}]},
            ("GET", "/git/commits/b1"): {"tree": {"sha": "t0"}},
            ("POST", "/git/trees"): {"sha": "t1"},
            ("POST", "/git/commits"): {"sha": "c1"},
            ("POST", "/git/refs"): {"ref": "x"},
            ("POST", "/pulls"): {"number": 3, "html_url": "https://gh.test/pull/3"},
            ("POST", "/issues/3/labels"): [],
            ("GET", "/pulls/3"): {"state": "closed", "merged": False, "html_url": "u"},
            ("PATCH", "/pulls/3"): {},
        }
    )
    host = GitHubHost("o/kb", "tok", "main", "https://api.test", transport)
    base = host.snapshot()
    assert base.paths == ["kb/terms/TERM-a.md"]
    commit = host.propose("kb-draft/s1-ab", base.sha, {"kb/terms/TERM-x.md": "n"}, "m")
    assert commit.sha == "c1" and commit.base_sha == "b1"
    writes = [(c[1].rsplit("/git/", 1)[1], c[3]) for c in calls if c[0] == "POST"]
    assert [w[0] for w in writes] == ["trees", "commits", "refs"]
    assert writes[0][1]["base_tree"] == "t0" and writes[1][1]["parents"] == ["b1"]
    assert writes[2][1] == {"ref": "refs/heads/kb-draft/s1-ab", "sha": "c1"}
    assert host.open_review("kb-draft/s1-ab", "t", "d", ["gate-0"]).url.endswith("/pull/3")
    assert host.review_state(3).state == "closed"
    host.close_review(3)
    assert calls[-1][3] == {"state": "closed"}


def test_missing_permission_is_named():
    refusal = {
        "error": "insufficient_granular_scope",
        "error_description": "Access denied: Your token lacks [Merge Request: Create].",
    }
    host, _ = gitlab({("POST", "/merge_requests"): (403, refusal)})
    with pytest.raises(GitHostError) as exc:
        host.open_review("b", "t", "d", [])
    assert exc.value.status == 403 and exc.value.missing == "Merge Request: Create"


def test_writes_outside_kb_are_refused():
    for bad in ["README.md", "kb/../.github/x.yml", "/etc/passwd", "src/kb/a.md"]:
        with pytest.raises(GitHostError):
            check_paths({bad: "x"})
    check_paths({"kb/rules/RULE-0001.md": "ok"})


def test_http_error_does_not_leak_token():
    transport, _ = recorder({})
    host = GitLabHost("https://gl.test", "grp/kb", "SECRET-TOKEN", "main", transport)
    with pytest.raises(GitHostError) as exc:
        host.snapshot()
    assert "SECRET-TOKEN" not in str(exc.value)


def test_labels_are_optional_on_github():
    transport, _ = recorder({("POST", "/pulls"): {"number": 3, "html_url": "https://gh.test/3"}})
    host = GitHubHost("o/kb", "tok", "main", "https://api.test", transport)
    assert host.open_review("b", "t", "d", ["gate-0"]).number == 3


def run_to_pass(db, sub, hosts=None):
    process_submission(db, sub.id, Settings(guard_config=None), scripted(), GuardConfig(), hosts, 1)
    db.commit()


def test_open_mr_commits_only_verified_files(db, setup):  # noqa: F811
    _, _, sub = setup
    run_to_pass(db, sub)
    host = FakeHost()
    open_merge_request(db, sub.id, host)
    db.commit()
    row = db.get(tables.Submission, sub.id)
    assert (
        row.status == "mr_opened"
        and row.mr_url.endswith("/1")
        and row.branch.startswith("kb-draft/s1-")
    )
    committed = host.branches[row.branch]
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
    assert sync_review(db, sub.id, dev_account(db, "ba1"), host) == "merged"
    assert db.get(tables.Submission, sub.id).status == "merged"


def test_existing_kb_ids_avoid_collisions(db, setup):  # noqa: F811
    _, _, sub = setup
    host = FakeHost(existing=["kb/rules/RULE-0001.md", "kb/rules/RULE-0002.md"])
    run_to_pass(db, sub, hosts=lambda *_: host)
    ids = {d.kb_id for d in db.execute(select(tables.DraftItem)).scalars()}
    assert (
        "RULE-0001" not in ids
        and "RULE-0002" not in ids
        and any(i.startswith("RULE-") for i in ids)
    )
