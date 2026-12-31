import json
import threading
import time
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import func, select, update

from sdlc_brain.api.app import create_app
from sdlc_brain.db.models import AuditEvent, GitServer, GitToken, Job, Project, Submission
from sdlc_brain.githost import GitHostError, GitHubHost, GitLabHost, Review
from sdlc_brain.guard import GuardConfig
from sdlc_brain.guard.context import KbContext
from sdlc_brain.guard.machine import run_machine
from sdlc_brain.services.access import Role
from sdlc_brain.services.ingest import ingest_raw, load_segments
from sdlc_brain.services.persist import load_items
from sdlc_brain.services.process import process_submission
from sdlc_brain.services.submissions import create_submission
from sdlc_brain.settings import Settings
from sdlc_brain.store import LocalRawStore
from sdlc_brain.worker import run_once

from .fakehost import FakeHost
from .people import join, make_account, sign_in
from .scripts import SAMPLES, scripted
from .test_auth import password_settings
from .test_githost import recorder


@pytest.fixture
def world(engine, db, tmp_path):
    host = FakeHost()
    used = []

    def hosts(session, project, account):
        used.append(account.code)
        return host

    settings = password_settings(tmp_path, rate_limit=False)
    app = create_app(settings, engine=engine, providers=scripted(), hosts=hosts)
    server = GitServer(kind="gitlab", name="GL", base_url="https://gl.test")
    db.add(server)
    db.flush()
    project = Project(name="A", git_server_id=server.id, git_project="g/kb")
    db.add(project)
    db.commit()
    people = {}
    for role in ("ba", "tech_lead", "dev_leader", "dev", "tester", "viewer", "pm", "project_admin"):
        person = make_account(db, role, name=f"Tên {role}")
        join(db, project.id, person.id, Role(role))
        db.add(
            GitToken(
                account_id=person.id, server_id=server.id, token_sealed="x", hint="", username=role
            )
        )
        people[role] = person
    boss = make_account(db, "qt01", is_admin=True)
    db.add(
        GitToken(account_id=boss.id, server_id=server.id, token_sealed="x", hint="", username="qt")
    )
    raw = ingest_raw(
        db, LocalRawStore(tmp_path), project_id=project.id, name="intake.md",
        data=(SAMPLES / "intake.md").read_bytes(), user=people["dev"], max_bytes=10**6,
    )  # fmt: skip
    sub = create_submission(
        db, project_id=project.id, raw_ids=[raw.id], title="Lô", user=people["dev"]
    )
    db.commit()
    process_submission(db, sub.id, Settings(guard_config=None), scripted(), GuardConfig())
    db.commit()

    def work():
        while run_once(engine, settings, scripted(), hosts=hosts):
            pass

    work()
    path = f"/api/submissions/{sub.id}"
    return SimpleNamespace(
        app=app, db=db, host=host, used=used, people=people, sub=sub.id, path=path, work=work,
        client=lambda code: sign_in(app, code), server=server.id, project=project.id,
    )  # fmt: skip


def opened(world, code="dev"):
    client = world.client(code)
    asked = client.post(f"{world.path}/merge-request")
    assert asked.status_code == 202 and asked.json()["status"] == "mr_opening"
    world.work()
    assert client.get(world.path).json()["status"] == "mr_opened"
    world.used.clear()


def events(world):
    world.db.expire_all()
    return [(e.action, e.actor) for e in world.db.scalars(select(AuditEvent)) if "mr." in e.action]


def test_merge_request_is_opened_as_the_person_who_asked(world):
    client = world.client("dev")
    client.post(f"{world.path}/merge-request")
    world.work()
    assert world.used == ["dev"]
    assert "Người đề xuất: Tên dev (dev)" in world.host.reviews[0][2]
    assert events(world) == [("mr.request", "dev"), ("mr.open", "dev")]
    assert world.db.get(Submission, world.sub).mr_sha == "head456"


@pytest.mark.parametrize("role", ["ba", "tech_lead", "dev_leader"])
def test_approvers_merge_with_their_own_account(world, role):
    opened(world)
    merged = world.client(role).post(f"{world.path}/merge")
    assert merged.status_code == 200, merged.text
    body = merged.json()
    assert body["status"] == "merged" and body["merged_by_name"] == f"Tên {role}"
    assert body["merged_at"] is not None
    assert world.used == [role] and world.host.merges == [(1, "head456")]
    assert events(world)[-1] == ("mr.merge", role)


def test_approver_may_merge_their_own_proposal(world):
    opened(world, "ba")
    assert world.client("ba").post(f"{world.path}/merge").status_code == 200


@pytest.mark.parametrize("role", ["dev", "tester", "viewer", "pm", "project_admin", "qt01"])
def test_everyone_else_is_stopped_before_git_is_called(world, role):
    opened(world)
    assert world.client(role).post(f"{world.path}/merge").status_code == 403
    assert world.used == [] and world.host.merges == []


def test_content_changed_on_git_is_not_merged(world):
    opened(world)
    world.host.head = "ai-do-day-them"
    refused = world.client("ba").post(f"{world.path}/merge")
    assert refused.status_code == 409 and "đã khác bản đã kiểm" in refused.json()["detail"]
    assert world.client("ba").get(world.path).json()["status"] == "mr_opened"


@pytest.mark.parametrize(
    "status,alive,blocked,words",
    [
        (401, False, None, "token mới"),
        (401, True, None, "chưa được merge"),
        (403, True, None, "thiếu quyền"),
        (404, True, None, "Không thấy"),
        (405, True, "MR còn thiếu phê duyệt trên Git", "thiếu phê duyệt"),
        (422, True, None, "chưa cho merge"),
        (503, True, None, "thử lại"),
    ],
)
def test_each_refusal_says_what_to_do(world, status, alive, blocked, words):
    opened(world)
    world.host.refuse, world.host.alive, world.host.blocked = status, alive, blocked
    refused = world.client("ba").post(f"{world.path}/merge")
    assert refused.status_code == 409 and words in refused.json()["detail"]
    assert world.client("ba").get(world.path).json()["status"] == "mr_opened"


def test_answer_lost_after_git_merged_still_counts(world):
    opened(world)
    world.host.cut_after_merge = True
    merged = world.client("ba").post(f"{world.path}/merge").json()
    assert (merged["status"], merged["merged_by_name"]) == ("merged", "Tên ba")


def test_already_merged_on_git_is_not_credited_to_the_clicker(world):
    opened(world)
    world.host.state, world.host.refuse = "merged", 405
    merged = world.client("ba").post(f"{world.path}/merge").json()
    assert (merged["status"], merged["merged_by_name"]) == ("merged", None)


def test_two_people_clicking_merge_once(world):
    opened(world)
    clients = [world.client("ba"), world.client("tech_lead")]
    gate, codes = threading.Barrier(2), []

    def click(client):
        gate.wait()
        codes.append(client.post(f"{world.path}/merge").status_code)

    threads = [threading.Thread(target=click, args=(c,)) for c in clients]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert codes == [200, 200] and len(world.host.merges) == 1
    assert [a for a, _ in events(world)].count("mr.merge") == 1


def test_nothing_to_merge_before_a_request_exists(world):
    assert world.client("ba").post(f"{world.path}/merge").status_code == 409


def test_request_from_before_the_upgrade_is_left_to_git(world):
    opened(world)
    world.db.expire_all()
    world.db.get(Submission, world.sub).mr_sha = None
    world.db.commit()
    refused = world.client("ba").post(f"{world.path}/merge")
    assert refused.status_code == 409 and "trên Git" in refused.json()["detail"]
    assert world.host.merges == []


def test_failure_to_open_is_shown_and_can_be_tried_again(world):
    world.host.broken = GitHostError("POST /commits trả 500", 500)
    client = world.client("dev")
    client.post(f"{world.path}/merge-request")
    world.work()
    failed = client.get(world.path).json()
    assert failed["status"] == "warned" and "thử lại" in failed["mr_error"]
    world.host.broken = None
    again = client.post(f"{world.path}/merge-request").json()
    assert again["mr_error"] is None
    world.work()
    done = client.get(world.path).json()
    assert done["status"] == "mr_opened" and done["mr_error"] is None
    assert len(world.host.branches) == 1


def test_worker_crash_while_opening_frees_the_batch(engine, world):
    world.client("dev").post(f"{world.path}/merge-request")

    def crash(*_):
        raise RuntimeError("hỏng bất ngờ")

    settings = password_settings("/tmp")
    for _ in range(3):
        run_once(engine, settings, scripted(), hosts=crash)
        world.db.execute(update(Job).values(run_after=func.now()))
        world.db.commit()
    seen = world.client("dev").get(world.path).json()
    assert seen["status"] == "warned" and "RuntimeError" in seen["mr_error"]
    assert "hỏng bất ngờ" not in seen["mr_error"]


def test_second_click_does_not_open_twice(world):
    client = world.client("dev")
    assert client.post(f"{world.path}/merge-request").status_code == 202
    assert client.post(f"{world.path}/merge-request").status_code == 409
    world.work()
    assert len(world.host.reviews) == 1


def test_proposer_locked_before_the_worker_starts(world):
    world.client("dev").post(f"{world.path}/merge-request")
    world.client("qt01").patch(f"/api/accounts/{world.people['dev'].id}", json={"is_active": False})
    world.work()
    seen = world.client("ba").get(world.path).json()
    assert seen["status"] == "warned" and "khóa" in seen["mr_error"]
    assert world.host.branches == {}


def test_request_closed_on_git_can_be_proposed_again(world):
    opened(world)
    world.host.state = "closed"
    seen = world.client("viewer").post(f"{world.path}/sync-review").json()
    assert seen["status"] == "warned" and seen["mr_url"] is None and "đóng" in seen["mr_error"]
    world.host.state = "open"
    opened(world)


def test_merging_needs_your_own_token(world):
    opened(world)
    ba = world.people["ba"]
    world.db.delete(world.db.get(GitToken, (ba.id, world.server)))
    world.db.commit()
    refused = world.client("ba").post(f"{world.path}/merge")
    assert refused.status_code == 409 and refused.json()["code"] == "git_token_required"


def second_batch(world):
    sub = create_submission(
        world.db, project_id=world.project, raw_ids=[1], title="Lô 2", user=world.people["dev"]
    )
    world.db.commit()
    process_submission(world.db, sub.id, Settings(guard_config=None), scripted(), GuardConfig())
    world.db.commit()
    world.work()
    return f"/api/submissions/{sub.id}"


def ids(host):
    return {p.rsplit("/", 1)[1].removesuffix(".md") for p in host.files}


def test_later_batch_never_overwrites_approved_knowledge(world):
    second = second_batch(world)
    opened(world)
    ba = world.client("ba")
    assert ba.post(f"{world.path}/merge").status_code == 200
    approved = dict(world.host.files)
    assert ba.post(f"{second}/merge-request").status_code == 202
    world.work()
    assert ba.get(second).json()["mr_error"] is None
    assert ba.post(f"{second}/merge").status_code == 200
    assert {p: world.host.files[p] for p in approved} == approved
    assert len(world.host.files) == 2 * len(approved)
    assert {"RULE-0001", "RULE-0003", "FEAT-0002", "TERM-don-nong-2"} <= ids(world.host)
    assert "RULE-0001 → RULE-0003" in world.host.reviews[1][2]


def test_new_ids_are_used_everywhere_in_the_batch(world):
    second = second_batch(world)
    opened(world)
    ba = world.client("ba")
    ba.post(f"{world.path}/merge")
    ba.post(f"{second}/merge-request")
    world.work()
    seen = ba.get(f"{second}/compare").json()
    shown = {i["kb_id"] for i in seen["items"]}
    assert shown.isdisjoint({"RULE-0001", "FEAT-0001", "TC-0001", "Q-0001"})
    text = json.dumps(seen["items"], ensure_ascii=False) + json.dumps(seen["findings"])
    for old in ("RULE-0001", "RULE-0002", "FEAT-0001", "TC-0001", "Q-0001"):
        assert old not in text, old
    assert "AC-FEAT-0002-1" in text
    assert {q["kb_id"] for q in ba.get(f"{second}/questions").json()} <= shown
    items = load_items(world.db, 2, 1)
    segments, ranks = load_segments(world.db, [1])
    context = KbContext(
        items=items, segments={s.id: s for s in segments}, existing_ids=ids(world.host), ranks=ranks
    )
    assert [f for f in run_machine(context, GuardConfig()) if f.severity == "blocker"] == []


def test_two_open_proposals_with_the_same_ids_end_well(world):
    second = second_batch(world)
    opened(world)
    [first] = world.host.branches.values()
    first["kb/rules/RULE-0001.md"] = "quy tắc khác, đã duyệt"
    ba = world.client("ba")
    ba.post(f"{second}/merge-request")
    world.work()
    assert ba.post(f"{world.path}/merge").status_code == 200
    approved = dict(world.host.files)
    clash = ba.post(f"{second}/merge")
    assert clash.status_code == 409 and "Rút đề xuất" in clash.json()["detail"]
    back = ba.post(f"{second}/withdraw").json()
    assert back["status"] == "warned" and back["mr_url"] is None and world.host.closed == [2]
    ba.post(f"{second}/merge-request")
    world.work()
    assert ba.post(f"{second}/merge").status_code == 200
    assert {p: world.host.files[p] for p in approved} == approved


def test_failed_openings_never_use_up_the_batch(world):
    client = world.client("dev")
    world.host.review_broken = GitHostError(
        "POST /merge_requests trả 403", 403, "Merge Request: Create"
    )
    for _ in range(7):
        assert client.post(f"{world.path}/merge-request").status_code == 202
        world.work()
    failed = client.get(world.path).json()["mr_error"]
    assert "Merge Request: Create" in failed and "/api/v4" not in failed and "trả 403" not in failed
    world.host.review_broken = None
    client.post(f"{world.path}/merge-request")
    world.work()
    assert client.get(world.path).json()["status"] == "mr_opened"


@pytest.mark.parametrize(
    "status,words",
    [
        (401, "token mới"),
        (403, "thiếu quyền"),
        (404, "Không thấy kho"),
        (400, "từ chối"),
        (None, "thử lại"),
    ],
)
def test_opening_errors_are_plain_vietnamese(world, status, words):
    world.host.broken = GitHostError("POST /api/v4/projects/g%2Fkb trả lỗi", status)
    client = world.client("dev")
    client.post(f"{world.path}/merge-request")
    world.work()
    message = client.get(world.path).json()["mr_error"]
    assert words in message and "/api/v4" not in message


@pytest.mark.parametrize(
    "role,allowed", [("dev", True), ("ba", True), ("viewer", False), ("pm", False)]
)
def test_who_can_withdraw(world, role, allowed):
    opened(world)
    reply = world.client(role).post(f"{world.path}/withdraw")
    assert reply.status_code == (200 if allowed else 403)


def test_withdrawing_when_the_repo_is_gone_frees_the_project(world):
    opened(world)
    world.host.unreadable = GitHostError("GET /merge_requests/1 trả 404", 404)
    lead = world.client("project_admin")
    move = {"git_server_id": world.server, "git_project": "g/ten-moi"}
    assert lead.put(f"/api/projects/{world.project}/git", json=move).status_code == 409
    seen = world.client("ba").post(f"{world.path}/withdraw").json()
    assert seen["status"] == "warned" and "trên Git" in seen["mr_error"]
    assert lead.put(f"/api/projects/{world.project}/git", json=move).status_code == 200
    assert ("mr.withdraw", "ba") in events(world)


def test_withdrawing_a_merged_request_records_the_merge(world):
    opened(world)
    world.host.state = "merged"
    seen = world.client("ba").post(f"{world.path}/withdraw").json()
    assert seen["status"] == "merged" and world.host.closed == []


def test_repo_cannot_change_while_a_request_is_being_opened(world):
    world.client("dev").post(f"{world.path}/merge-request")
    move = {"git_server_id": world.server, "git_project": "g/khac"}
    lead = world.client("project_admin")
    assert lead.put(f"/api/projects/{world.project}/git", json=move).status_code == 409


def test_removed_member_does_not_open_a_request_later(world):
    world.client("dev").post(f"{world.path}/merge-request")
    world.client("project_admin").delete(
        f"/api/projects/{world.project}/members/{world.people['dev'].id}"
    )
    world.work()
    seen = world.client("ba").get(world.path).json()
    assert seen["status"] == "warned" and "không còn quyền" in seen["mr_error"]
    assert world.host.branches == {}


def test_status_sync_is_audited(world):
    opened(world)
    world.host.state = "merged"
    world.client("viewer").post(f"{world.path}/sync-review")
    assert ("mr.synced", "viewer") in events(world)


def test_slow_git_does_not_freeze_everyone_else(world):
    opened(world)
    gate, waiting = threading.Event(), []

    def slow(number):
        waiting.append(1)
        gate.wait(20)
        return Review(number=number, url="u", state="open")

    world.host.review_state = slow
    client = world.client("ba")
    threads = [
        threading.Thread(target=client.post, args=(f"{world.path}/sync-review",)) for _ in range(25)
    ]
    for t in threads:
        t.start()
    while not waiting:
        time.sleep(0.01)
    started = time.monotonic()
    try:
        assert client.get("/api/auth/me").status_code == 200
        assert time.monotonic() - started < 2
    finally:
        gate.set()
        for t in threads:
            t.join()


def test_gitlab_merge_call():
    transport, calls = recorder(
        {("PUT", "/merge_requests/7/merge"): {"state": "merged", "merge_commit_sha": "m1"}}
    )
    host = GitLabHost("https://gl.test", "grp/kb", "tok", "main", transport)
    assert host.merge_review(7, "head1") == "m1"
    assert calls[0][3] == {"sha": "head1", "should_remove_source_branch": True}


def test_github_merge_call():
    transport, calls = recorder({("PUT", "/pulls/3/merge"): {"merged": True, "sha": "m2"}})
    host = GitHubHost("o/kb", "tok", "main", "https://api.test", transport)
    assert host.merge_review(3, "c1") == "m2" and calls[0][3] == {"sha": "c1"}


def test_merge_is_sent_once_even_when_git_stumbles():
    transport, calls = recorder({("PUT", "/merge_requests/7/merge"): (502, {})})
    host = GitLabHost("https://gl.test", "grp/kb", "tok", "main", transport)
    with pytest.raises(GitHostError) as exc:
        host.merge_review(7, "head1")
    assert exc.value.status == 502 and len(calls) == 1


@pytest.mark.parametrize(
    "state,words",
    [
        ("conflict", "xung đột"),
        ("not_approved", "phê duyệt"),
        ("ci_must_pass", "Pipeline"),
        ("ci_still_running", "Pipeline"),
        ("checking", "vài giây"),
        ("discussions_not_resolved", "thảo luận"),
        ("trạng thái lạ", None),
        (None, None),
    ],
)
def test_gitlab_explains_why_a_merge_is_blocked(state, words):
    transport, _ = recorder({("GET", "/merge_requests/7"): {"detailed_merge_status": state}})
    reason = GitLabHost("https://gl.test", "g/kb", "t", "main", transport).why_blocked(7)
    assert reason is None if words is None else words in reason


@pytest.mark.parametrize(
    "state,words", [("dirty", "xung đột"), ("blocked", "phê duyệt"), ("x", None)]
)
def test_github_explains_why_a_merge_is_blocked(state, words):
    transport, _ = recorder({("GET", "/pulls/3"): {"mergeable_state": state}})
    reason = GitHubHost("o/kb", "t", "main", "https://api.test", transport).why_blocked(3)
    assert reason is None if words is None else words in reason


@pytest.mark.parametrize("status,alive", [(200, True), (401, False), (403, True), (500, True)])
def test_token_check(status, alive):
    transport = httpx.MockTransport(
        lambda r: httpx.Response(status, json={"username": "a", "login": "a"})
    )
    assert GitLabHost("https://gl.test", "g/kb", "t", "main", transport).token_alive() is alive
    assert GitHubHost("o/kb", "t", "main", "https://api.test", transport).token_alive() is alive
