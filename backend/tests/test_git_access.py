import json
import logging
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import select

from sdlc_brain.api.app import create_app
from sdlc_brain.db.models import AuditEvent, GitServer, GitToken, Job, Project, Submission
from sdlc_brain.services.access import Role
from sdlc_brain.services.git_access import GitTokenMissing, default_hosts
from sdlc_brain.services.ingest import ingest_raw
from sdlc_brain.store import LocalRawStore

from .people import PASSWORD, join, make_account, sign_in
from .scripts import SAMPLES, scripted
from .test_auth import password_settings

LAB = "https://git.cong-ty.test"
TOKENS = {
    "glpat-an-0001": {"username": "an.nguyen", "scopes": ["api"], "expires_at": "2027-06-30"},
    "glpat-binh-02": {"username": "binh.tran", "scopes": ["api"], "expires_at": None},
    "glpat-doc-003": {"username": "chi", "scopes": ["read_api"], "expires_at": None},
    "glpat-push-04": {"username": "chi", "scopes": ["write_repository"], "expires_at": None},
    "glpat-xoay-06": {"username": "chi", "scopes": ["read_api", "self_rotate"], "expires_at": None},
    "glpat-nho-005": {"username": "chi", "scopes": [], "granular_scopes": [{"project_id": 1}]},
}


class Lab:
    def __init__(self):
        self.seen = []
        self.old = False
        self.redirect = None

    def __call__(self, request):
        token = request.headers.get("private-token") or request.headers.get("authorization")
        self.seen.append((request.url.host, request.url.path, token))
        if self.redirect:
            return httpx.Response(302, headers={"location": self.redirect})
        if request.url.host == "api.github.com":
            if token != "Bearer github_pat_1":
                return httpx.Response(401, json={})
            until = {"github-authentication-token-expiration": "2027-03-01 00:00:00 UTC"}
            return httpx.Response(200, json={"login": "octo-an"}, headers=until)
        known = TOKENS.get(token)
        if known is None:
            return httpx.Response(401, json={"message": "401 Unauthorized"})
        if request.url.path == "/api/v4/user":
            return httpx.Response(200, json={"username": known["username"]})
        if request.url.path == "/api/v4/personal_access_tokens/self":
            return httpx.Response(404, json={}) if self.old else httpx.Response(200, json=known)
        if "/repository/branches/" in request.url.path:
            return httpx.Response(200, json={"commit": {"id": "base1"}})
        return httpx.Response(200, json=[])


@pytest.fixture
def world(engine, db, tmp_path):
    lab = Lab()
    settings = password_settings(tmp_path, rate_limit=False)
    transport = httpx.MockTransport(lab)
    app = create_app(settings, engine=engine, providers=scripted(), git_transport=transport)
    make_account(db, "qt01", is_admin=True)
    an, binh = make_account(db, "an"), make_account(db, "binh")
    a, b = Project(name="A"), Project(name="B bí mật")
    db.add_all([a, b])
    db.commit()
    join(db, a.id, an.id, Role.BA, Role.PROJECT_ADMIN)
    join(db, a.id, binh.id, Role.DEV)
    join(db, b.id, an.id, Role.PROJECT_ADMIN)
    boss = sign_in(app, "qt01")
    made = boss.post(
        "/api/git-servers", json={"kind": "gitlab", "name": "GitLab công ty", "base_url": LAB + "/"}
    )
    assert made.status_code == 201, made.text
    return SimpleNamespace(
        app=app, db=db, lab=lab, settings=settings, transport=transport, boss=boss,
        server=made.json()["id"], a=a.id, b=b.id, an=sign_in(app, "an"), binh=sign_in(app, "binh"),
        an_account=an, binh_account=binh, tmp=tmp_path,
    )  # fmt: skip


def save(world, client, token, server=None):
    return client.put(f"/api/me/git-tokens/{server or world.server}", json={"token": token})


def set_repo(world, client=None, project=None, repo="nhom/kb", **extra):
    body = {"git_server_id": world.server, "git_project": repo, **extra}
    return (client or world.an).put(f"/api/projects/{project or world.a}/git", json=body)


def test_token_is_checked_sealed_and_never_shown_again(world, caplog):
    with caplog.at_level(logging.DEBUG):
        saved = save(world, world.an, " glpat-an-0001 ")
    assert saved.status_code == 200
    expected = {
        "server_id": world.server,
        "username": "an.nguyen",
        "hint": "…0001",
        "expires_at": "2027-06-30",
    }
    assert {k: saved.json()[k] for k in expected} == expected
    row = world.db.scalar(select(GitToken))
    events = world.db.scalars(select(AuditEvent)).all()
    everything = saved.text + world.an.get("/api/me/git-tokens").text + row.token_sealed
    everything += caplog.text + json.dumps([e.detail for e in events])
    assert "glpat-an" not in everything


def test_nobody_else_sees_my_token(world):
    save(world, world.an, "glpat-an-0001")
    assert world.binh.get("/api/me/git-tokens").json() == []
    assert world.boss.get("/api/me/git-tokens").json() == []
    assert len(world.an.get("/api/me/git-tokens").json()) == 1


@pytest.mark.parametrize(
    "bad,hint",
    [
        ("glpat-sai", "chưa đúng"),
        ("glpat-doc-003", "api"),
        ("glpat-push-04", "api"),
        ("glpat-xoay-06", "api"),
    ],
)
def test_unusable_token_is_explained_and_the_old_one_stays(world, bad, hint):
    save(world, world.an, "glpat-an-0001")
    refused = save(world, world.an, bad)
    assert refused.status_code == 422 and hint in refused.json()["detail"]
    assert bad not in refused.text
    assert world.an.get("/api/me/git-tokens").json()[0]["username"] == "an.nguyen"


def test_token_limited_to_one_repo_is_accepted(world):
    assert save(world, world.an, "glpat-nho-005").status_code == 200


def test_old_gitlab_without_self_lookup_still_works(world):
    world.lab.old = True
    saved = save(world, world.an, "glpat-an-0001")
    assert saved.status_code == 200 and saved.json()["expires_at"] is None


def test_github_token(world):
    body = {"kind": "github", "name": "GitHub", "base_url": "https://api.github.com"}
    server = world.boss.post("/api/git-servers", json=body).json()["id"]
    saved = save(world, world.an, "github_pat_1", server).json()
    assert (saved["username"], saved["expires_at"]) == ("octo-an", "2027-03-01")


def test_token_does_not_follow_a_redirect(world):
    world.lab.redirect = "https://ke-xau.test/thu-thap"
    assert save(world, world.an, "glpat-an-0001").status_code == 422
    assert {host for host, _, _ in world.lab.seen} == {"git.cong-ty.test"}


def test_each_person_uses_their_own_token(world):
    save(world, world.an, "glpat-an-0001")
    save(world, world.binh, "glpat-binh-02")
    assert set_repo(world).status_code == 200
    world.db.expire_all()
    project = world.db.get(Project, world.a)
    hosts = default_hosts(world.settings, world.transport)
    world.lab.seen.clear()
    for account in (world.an_account, world.binh_account):
        hosts(world.db, project, account).list_files("kb")
    assert [t for _, _, t in world.lab.seen] == ["glpat-an-0001"] * 2 + ["glpat-binh-02"] * 2
    boss = world.db.merge(make_account(world.db, "qt02", is_admin=True))
    with pytest.raises(GitTokenMissing, match="GitLab công ty"):
        hosts(world.db, project, boss)
    project.git_server_id = None
    assert hosts(world.db, project, boss) is None


def test_locking_an_account_deletes_its_tokens(world):
    save(world, world.an, "glpat-an-0001")
    save(world, world.binh, "glpat-binh-02")
    world.boss.patch(f"/api/accounts/{world.an_account.id}", json={"is_active": False})
    assert world.db.scalars(select(GitToken.account_id)).all() == [world.binh_account.id]


def test_admin_resetting_a_password_cannot_borrow_the_token(world):
    save(world, world.an, "glpat-an-0001")
    path = f"/api/accounts/{world.an_account.id}/reset-password"
    assert world.boss.post(path).status_code == 200
    assert world.db.scalars(select(GitToken)).all() == []


def test_changing_my_own_password_keeps_the_token(world):
    save(world, world.an, "glpat-an-0001")
    body = {"current": PASSWORD, "new": "đồng lúa chín vàng ươm"}
    assert world.an.post("/api/auth/password", json=body).status_code == 204
    assert len(world.an.get("/api/me/git-tokens").json()) == 1


def test_removing_my_token(world):
    save(world, world.an, "glpat-an-0001")
    assert world.an.delete(f"/api/me/git-tokens/{world.server}").status_code == 204
    assert world.an.delete(f"/api/me/git-tokens/{world.server}").status_code == 404
    assert save(world, world.an, "glpat-an-0001", 999).status_code == 404


@pytest.mark.parametrize(
    "url",
    [
        "http://git.cong-ty.test",
        "ftp://git.cong-ty.test",
        "https://user:pw@git.cong-ty.test",
        "https://git.cong-ty.test/?x=1",
        "https://",
        "git.cong-ty.test",
    ],
)
def test_unsafe_server_addresses_are_refused(world, url):
    body = {"kind": "gitlab", "name": "X", "base_url": url}
    assert world.boss.post("/api/git-servers", json=body).status_code == 422


def test_server_addresses_are_unique_and_local_http_is_allowed(world):
    again = {"kind": "gitlab", "name": "Khác", "base_url": "https://GIT.cong-ty.test/"}
    assert world.boss.post("/api/git-servers", json=again).status_code == 409
    local = {"kind": "gitlab", "name": "Máy tôi", "base_url": "http://127.0.0.1:8099"}
    assert world.boss.post("/api/git-servers", json=local).status_code == 201


def test_only_the_system_admin_adds_or_removes_servers(world):
    body = {"kind": "gitlab", "name": "X", "base_url": "https://x.test"}
    assert world.an.post("/api/git-servers", json=body).status_code == 403
    assert world.an.delete(f"/api/git-servers/{world.server}").status_code == 403
    assert [s["name"] for s in world.an.get("/api/git-servers").json()] == ["GitLab công ty"]


def test_server_in_use_stays_and_removal_takes_its_tokens(world):
    save(world, world.an, "glpat-an-0001")
    set_repo(world)
    path = f"/api/git-servers/{world.server}"
    assert world.boss.delete(path).status_code == 409
    set_repo(world, git_server_id=None, repo=None)
    assert world.boss.delete(path).status_code == 204
    assert world.db.scalars(select(GitToken)).all() == []


def test_two_projects_never_share_a_repo(world):
    assert set_repo(world, repo="Nhom/KB").json()["git_project"] == "Nhom/KB"
    for same in ("nhom/kb", "nhom/kb.git", "/nhom/kb/"):
        clash = set_repo(world, project=world.b, repo=same)
        assert clash.status_code == 409 and "bí mật" not in clash.text and '"A"' not in clash.text
    assert set_repo(world, project=world.b, repo="nhom/kb2").status_code == 200
    assert set_repo(world, repo="Nhom/KB", git_base_branch="develop").status_code == 200
    seen = world.an.get(f"/api/projects/{world.a}").json()
    assert (seen["git_server_name"], seen["git_base_branch"]) == ("GitLab công ty", "develop")


@pytest.mark.parametrize("repo", ["kb", "../../user", "nhom/../kb", "nhom/kb?x", "nhom kb/x", ""])
def test_odd_repo_names_are_refused(world, repo):
    assert set_repo(world, repo=repo).status_code == 422


@pytest.mark.parametrize("branch", ["", "a..b", "../x", "a b", "-x"])
def test_odd_branch_names_are_refused(world, branch):
    assert set_repo(world, git_base_branch=branch).status_code == 422


def test_unknown_server_is_refused(world):
    assert set_repo(world, git_server_id=999).status_code == 422


def test_repo_is_fixed_while_a_merge_request_is_open(world):
    set_repo(world)
    world.db.add(
        Submission(project_id=world.a, title="Lô", status="mr_opened", created_by="an", mr_iid=1)
    )
    world.db.commit()
    assert set_repo(world, repo="nhom/khac").status_code == 409
    assert set_repo(world, git_base_branch="develop").status_code == 409
    assert set_repo(world).status_code == 200


def new_batch(world):
    raw = ingest_raw(
        world.db, LocalRawStore(world.tmp), project_id=world.a, name="intake.md",
        data=(SAMPLES / "intake.md").read_bytes(), user=world.an_account, max_bytes=10**6,
    )  # fmt: skip
    world.db.commit()
    body = {"title": "Lô", "raw_ids": [raw.id]}
    return world.an.post(f"/api/projects/{world.a}/submissions", json=body)


def test_working_on_a_project_with_a_repo_needs_a_token(world):
    set_repo(world)
    refused = new_batch(world)
    assert refused.status_code == 409 and refused.json()["code"] == "git_token_required"
    assert world.db.scalars(select(Job)).all() == []
    save(world, world.an, "glpat-an-0001")
    assert new_batch(world).status_code == 201
    assert world.db.scalar(select(Job.payload))["account_id"] == world.an_account.id


def test_project_without_a_repo_needs_no_token(world):
    assert new_batch(world).status_code == 201


def test_servers_are_plain_rows(world):
    [row] = world.db.scalars(select(GitServer)).all()
    assert (row.kind, row.base_url) == ("gitlab", LAB)
