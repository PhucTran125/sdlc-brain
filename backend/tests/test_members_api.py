from types import SimpleNamespace

import pytest
from sqlalchemy import select, update

from sdlc_brain.api.app import create_app
from sdlc_brain.db.models import Account, AuditEvent, Project, ProjectMember
from sdlc_brain.services.access import Role

from .people import make_account, sign_in
from .scripts import scripted
from .test_auth import password_settings


@pytest.fixture
def world(engine, db, tmp_path):
    settings = password_settings(tmp_path, rate_limit=False)
    app = create_app(settings, engine=engine, providers=scripted())
    a, b = Project(name="A"), Project(name="B")
    db.add_all([a, b])
    db.commit()
    lead = make_account(db, "qtda", name="Hà")
    db.add(ProjectMember(project_id=a.id, account_id=lead.id, role=Role.PROJECT_ADMIN))
    db.commit()
    person = make_account(db, "nv01", name="Bùi An")
    return SimpleNamespace(
        app=app, db=db, a=a.id, b=b.id, lead=sign_in(app, "qtda"), lead_id=lead.id, person=person.id
    )


def members(world, project=None):
    return f"/api/projects/{project or world.a}/members"


def test_adding_a_member_opens_the_project_for_them(world):
    client = sign_in(world.app, "nv01")
    assert client.get(f"/api/projects/{world.a}").status_code == 404
    made = world.lead.put(f"{members(world)}/{world.person}", json={"roles": ["ba", "tester"]})
    assert made.status_code == 200 and made.json() == {
        "account_id": world.person,
        "code": "nv01",
        "name": "Bùi An",
        "is_active": True,
        "roles": ["ba", "tester"],
    }
    assert client.get(f"/api/projects/{world.a}").json()["roles"] == ["ba", "tester"]
    assert client.get(f"/api/projects/{world.b}").status_code == 404
    assert [m["code"] for m in world.lead.get(members(world)).json()] == ["nv01", "qtda"]


def test_roles_are_replaced_and_repeating_is_harmless(world):
    path = f"{members(world)}/{world.person}"
    for _ in range(2):
        assert world.lead.put(path, json={"roles": ["dev", "dev"]}).json()["roles"] == ["dev"]
    assert world.lead.put(path, json={"roles": ["viewer"]}).json()["roles"] == ["viewer"]
    rows = world.db.scalars(select(ProjectMember.role).filter_by(account_id=world.person)).all()
    assert rows == ["viewer"]


def test_losing_a_role_counts_from_the_next_request(world):
    path = f"{members(world)}/{world.person}"
    world.lead.put(path, json={"roles": ["ba"]})
    client = sign_in(world.app, "nv01")
    note = {"title": "x", "text": "- Một dòng ghi chú đủ dài\n"}
    assert client.post(f"/api/projects/{world.a}/notes", json=note).status_code == 201
    world.lead.put(path, json={"roles": ["viewer"]})
    assert client.post(f"/api/projects/{world.a}/notes", json=note).status_code == 403
    assert world.lead.delete(path).status_code == 204
    assert client.get(f"/api/projects/{world.a}").status_code == 404
    assert world.lead.delete(path).status_code == 404


def test_project_admin_stops_at_their_project(world):
    path = f"{members(world, world.b)}/{world.person}"
    assert world.lead.put(path, json={"roles": ["ba"]}).status_code == 404
    assert world.lead.get(members(world, world.b)).status_code == 404


def test_last_project_admin_may_leave_because_the_system_admin_can_return(world):
    make_account(world.db, "qt01", is_admin=True)
    assert world.lead.delete(f"{members(world)}/{world.lead_id}").status_code == 204
    boss = sign_in(world.app, "qt01")
    back = boss.put(f"{members(world)}/{world.lead_id}", json={"roles": ["project_admin"]})
    assert back.status_code == 200


@pytest.mark.parametrize("roles", [[], ["giám đốc"]])
def test_roles_must_be_known_and_not_empty(world, roles):
    reply = world.lead.put(f"{members(world)}/{world.person}", json={"roles": roles})
    assert reply.status_code == 422


def test_locked_or_missing_accounts_cannot_be_added(world):
    world.db.execute(update(Account).filter_by(code="nv01").values(is_active=False))
    world.db.commit()
    path = f"{members(world)}/{world.person}"
    assert world.lead.put(path, json={"roles": ["ba"]}).status_code == 409
    assert world.lead.put(f"{members(world)}/999", json={"roles": ["ba"]}).status_code == 404


def test_locked_member_stays_listed_and_can_be_removed(world):
    path = f"{members(world)}/{world.person}"
    world.lead.put(path, json={"roles": ["ba"]})
    world.db.execute(update(Account).filter_by(code="nv01").values(is_active=False))
    world.db.commit()
    assert world.lead.get(members(world)).json()[0]["is_active"] is False
    assert world.lead.delete(path).status_code == 204


def test_changes_are_audited_with_before_and_after(world):
    path = f"{members(world)}/{world.person}"
    world.lead.put(path, json={"roles": ["ba"]})
    world.lead.put(path, json={"roles": ["dev", "ba"]})
    world.lead.delete(path)
    events = world.db.scalars(select(AuditEvent).order_by(AuditEvent.id)).all()
    assert [e.detail for e in events] == [
        {"account": "nv01", "before": [], "after": ["ba"]},
        {"account": "nv01", "before": ["ba"], "after": ["ba", "dev"]},
        {"account": "nv01", "before": ["ba", "dev"], "after": []},
    ]
    assert {e.actor for e in events} == {"qtda"}


def test_candidates_are_found_by_code_or_name(world):
    for n in range(12):
        make_account(world.db, f"zz{n:02d}", name=f"Đông {n}")
    path = f"/api/projects/{world.a}/candidates"
    assert [c["code"] for c in world.lead.get(path, params={"q": "NV0"}).json()] == ["nv01"]
    for text in ("bùi", "Bui a", "BÙI AN"):
        assert [c["code"] for c in world.lead.get(path, params={"q": text}).json()] == ["nv01"]
    assert len(world.lead.get(path, params={"q": "đông"}).json()) == 10
    assert world.lead.get(path, params={"q": "%%"}).json() == []
    assert world.lead.get(path, params={"q": "a"}).status_code == 422
    world.db.execute(update(Account).filter_by(code="nv01").values(is_active=False))
    world.db.commit()
    assert world.lead.get(path, params={"q": "nv01"}).json() == []


def test_project_admin_renames_the_project(world):
    renamed = world.lead.put(f"/api/projects/{world.a}", json={"name": " Tên mới "})
    assert renamed.status_code == 200 and renamed.json()["name"] == "Tên mới"
    assert world.lead.put(f"/api/projects/{world.a}", json={"name": "  "}).status_code == 422


def test_role_guide_matches_the_rules(world):
    guide = sign_in(world.app, "nv01").get("/api/roles").json()
    assert [r["key"] for r in guide["roles"]] == [r.value for r in Role]
    ba = next(r for r in guide["roles"] if r["key"] == "ba")
    assert ba["name"] == "BA" and "kb.approve" in ba["permissions"]
    assert len(guide["permissions"]) == 7 and "kb.approve" not in guide["system_admin"]
