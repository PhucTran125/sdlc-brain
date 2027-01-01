import threading
import time
from types import SimpleNamespace

import pytest
from fastapi.routing import APIRoute
from sqlalchemy import delete

from sdlc_brain.api.app import create_app
from sdlc_brain.api.auth import admin_account, any_account, current_account
from sdlc_brain.db.models import Project, ProjectMember, Submission
from sdlc_brain.services.access import GRANTS, Permission, Role

from .people import make_account, sign_in
from .scripts import scripted
from .test_auth import password_settings

P = Permission
PUBLIC, SIGNED_IN, ANY, ADMIN = "public", "signed-in", "any-session", "admin"
PROJECT, SUB = "/api/projects/{project_id}", "/api/submissions/{submission_id}"
EXPECTED = {
    ("GET", "/healthz"): PUBLIC,
    ("GET", "/readyz"): PUBLIC,
    ("POST", "/api/auth/login"): PUBLIC,
    ("POST", "/api/auth/logout"): PUBLIC,
    ("GET", "/api/auth/me"): ANY,
    ("POST", "/api/auth/password"): ANY,
    ("GET", "/api/accounts"): ADMIN,
    ("POST", "/api/accounts"): ADMIN,
    ("PATCH", "/api/accounts/{account_id}"): ADMIN,
    ("POST", "/api/accounts/{account_id}/reset-password"): ADMIN,
    ("GET", "/api/projects"): SIGNED_IN,
    ("POST", "/api/projects"): ADMIN,
    ("GET", "/api/roles"): SIGNED_IN,
    ("GET", "/api/git-servers"): SIGNED_IN,
    ("POST", "/api/git-servers"): ADMIN,
    ("DELETE", "/api/git-servers/{server_id}"): ADMIN,
    ("GET", "/api/me/git-tokens"): SIGNED_IN,
    ("PUT", "/api/me/git-tokens/{server_id}"): SIGNED_IN,
    ("DELETE", "/api/me/git-tokens/{server_id}"): SIGNED_IN,
    ("GET", PROJECT): P.VIEW,
    ("PUT", PROJECT): P.CONFIGURE,
    ("GET", f"{PROJECT}/members"): P.MEMBERS_VIEW,
    ("PUT", f"{PROJECT}/members/{{account_id}}"): P.MEMBERS_EDIT,
    ("DELETE", f"{PROJECT}/members/{{account_id}}"): P.MEMBERS_EDIT,
    ("GET", f"{PROJECT}/candidates"): P.MEMBERS_EDIT,
    ("PUT", f"{PROJECT}/git"): P.CONFIGURE,
    ("GET", f"{PROJECT}/raws"): P.VIEW,
    ("POST", f"{PROJECT}/raws"): P.PROPOSE,
    ("POST", f"{PROJECT}/notes"): P.PROPOSE,
    ("GET", f"{PROJECT}/submissions"): P.VIEW,
    ("POST", f"{PROJECT}/submissions"): P.PROPOSE,
    ("GET", SUB): P.VIEW,
    ("GET", f"{SUB}/compare"): P.VIEW,
    ("GET", f"{SUB}/findings"): P.VIEW,
    ("GET", f"{SUB}/questions"): P.VIEW,
    ("GET", f"{SUB}/report"): P.VIEW,
    ("GET", f"{SUB}/events"): P.VIEW,
    ("POST", f"{SUB}/answers"): P.ANSWER,
    ("POST", f"{SUB}/retry"): P.PROPOSE,
    ("POST", f"{SUB}/merge-request"): P.PROPOSE,
    ("POST", f"{SUB}/merge"): P.APPROVE,
    ("POST", f"{SUB}/withdraw"): P.PROPOSE,
    ("POST", f"{SUB}/sync-review"): P.VIEW,
}
INSIDE = [key for key, needed in EXPECTED.items() if isinstance(needed, Permission)]
NOTHING = {
    "project_id": 999_999,
    "submission_id": 999_999,
    "account_id": 999_999,
    "server_id": 999_999,
}


def _calls(dependant):
    for dep in dependant.dependencies:
        yield dep.call
        yield from _calls(dep)


def _access(route):
    calls = list(_calls(route.dependant))
    inside = [c.access for c in calls if hasattr(c, "access")]
    if inside:
        assert len(inside) == 1, route.path
        return inside[0]
    for call, name in ((admin_account, ADMIN), (current_account, SIGNED_IN), (any_account, ANY)):
        if call in calls:
            return name
    return PUBLIC


def _api_routes(routes):
    for route in routes:
        if isinstance(route, APIRoute):
            yield route
        elif hasattr(route, "original_router"):
            yield from _api_routes(route.original_router.routes)


def declared_access(app):
    return {
        (method, route.path): _access(route)
        for route in _api_routes(app.routes)
        for method in route.methods
    }


def documented(app):
    return {(m.upper(), path) for path, ops in app.openapi()["paths"].items() for m in ops}


def fill(path, ids):
    return path.format(**ids)


@pytest.fixture
def world(engine, db, tmp_path):
    settings = password_settings(tmp_path, rate_limit=False)
    app = create_app(settings, engine=engine, providers=scripted(), sse_interval=0.01)
    project = Project(name="Của người khác")
    db.add(project)
    db.flush()
    sub = Submission(project_id=project.id, title="Lô", status="passed", created_by="x")
    db.add(sub)
    make_account(db, "nv01")
    other = make_account(db, "nv02")
    db.add(ProjectMember(project_id=project.id, account_id=other.id, role=Role.VIEWER))
    db.commit()
    ids = {
        "project_id": project.id,
        "submission_id": sub.id,
        "account_id": other.id,
        "server_id": 1,
    }
    return SimpleNamespace(app=app, ids=ids, outsider=sign_in(app, "nv01"), db=db)


def join(world, account_id, role):
    member = ProjectMember(project_id=world.ids["project_id"], account_id=account_id, role=role)
    world.db.add(member)
    world.db.commit()


def test_every_route_declares_its_access(world):
    assert declared_access(world.app) == EXPECTED
    assert documented(world.app) == set(EXPECTED)


@pytest.mark.parametrize("method,path", INSIDE)
def test_outsider_cannot_tell_a_real_project_from_a_missing_one(world, method, path):
    real = world.outsider.request(method, fill(path, world.ids))
    missing = world.outsider.request(method, fill(path, NOTHING))
    assert real.status_code == missing.status_code == 404
    assert real.json()["detail"] == missing.json()["detail"]


@pytest.mark.parametrize("role", list(Role))
def test_role_gets_exactly_what_the_table_says(world, role):
    join(world, 1, role)
    wrong = {}
    for method, path in INSIDE:
        status = world.outsider.request(method, fill(path, world.ids)).status_code
        allowed = EXPECTED[(method, path)] in GRANTS[role]
        if allowed != (status not in {401, 403, 404}) or (not allowed and status != 403):
            wrong[(method, path)] = status
    assert wrong == {}


def test_anonymous_callers_get_nothing(world):
    world.outsider.cookies.clear()
    for (method, path), needed in EXPECTED.items():
        if needed != PUBLIC:
            reply = world.outsider.request(method, fill(path, world.ids))
            assert reply.status_code == 401, (method, path)


def test_ordinary_people_cannot_reach_admin_routes(world):
    for (method, path), needed in EXPECTED.items():
        if needed == ADMIN:
            reply = world.outsider.request(method, fill(path, world.ids))
            assert reply.status_code == 403, (method, path)


def test_project_list_only_has_your_projects_and_what_you_may_do(world):
    assert world.outsider.get("/api/projects").json() == []
    join(world, 1, Role.TESTER)
    [mine] = world.outsider.get("/api/projects").json()
    assert mine["roles"] == ["tester"]
    assert sorted(mine["permissions"]) == ["kb.propose", "project.view"]
    one = world.outsider.get(f"/api/projects/{mine['id']}").json()
    assert one["permissions"] == mine["permissions"]


def test_system_admin_sees_every_project_and_makes_new_ones(world):
    make_account(world.db, "qt01", is_admin=True)
    boss = sign_in(world.app, "qt01")
    assert boss.post("/api/projects", json={"name": "Mới"}).json()["roles"] == []
    assert [p["name"] for p in boss.get("/api/projects").json()] == ["Của người khác", "Mới"]
    path = f"/api/submissions/{world.ids['submission_id']}"
    assert boss.post(f"{path}/merge-request").status_code == 403


def watch(client, path, done):
    def run():
        with client.stream("GET", path) as reply:
            for _ in reply.iter_text():
                pass
        done.set()

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread


@pytest.mark.parametrize("reason", ["removed", "signed-out"])
def test_open_progress_stream_ends_when_access_ends(world, reason):
    join(world, 1, Role.VIEWER)
    world.db.get(Submission, world.ids["submission_id"]).status = "processing"
    world.db.commit()
    other_tab = sign_in(world.app, "nv01")
    other_tab.cookies = world.outsider.cookies
    done = threading.Event()
    watch(world.outsider, fill(f"{SUB}/events", world.ids), done)
    time.sleep(0.2)
    assert not done.is_set()
    if reason == "removed":
        world.db.execute(delete(ProjectMember))
        world.db.commit()
    else:
        other_tab.post("/api/auth/logout")
    assert done.wait(3)


def test_open_streams_do_not_hold_database_connections(world):
    join(world, 1, Role.VIEWER)
    world.db.get(Submission, world.ids["submission_id"]).status = "processing"
    world.db.commit()
    engine = world.app.state.sessions.kw["bind"]
    before = engine.pool.checkedout()
    done = threading.Event()
    watch(world.outsider, fill(f"{SUB}/events", world.ids), done)
    time.sleep(0.2)
    samples = []
    for _ in range(20):
        samples.append(engine.pool.checkedout() - before)
        time.sleep(0.005)
    world.db.execute(delete(ProjectMember))
    world.db.commit()
    assert done.wait(3) and min(samples) == 0
