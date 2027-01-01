import pytest

from sdlc_brain.db.models import Project, ProjectMember
from sdlc_brain.services.access import Permission as P
from sdlc_brain.services.access import Role, permissions_of

from .people import make_account

VIEW, WORK = {P.VIEW}, {P.VIEW, P.PROPOSE}
APPROVER = WORK | {P.ANSWER, P.APPROVE}
TABLE = {
    Role.VIEWER: VIEW,
    Role.BA: APPROVER,
    Role.TESTER: WORK,
    Role.DEV: WORK,
    Role.DEV_LEADER: APPROVER | {P.MEMBERS_VIEW},
    Role.TECH_LEAD: APPROVER | {P.MEMBERS_VIEW},
    Role.PM: VIEW | {P.MEMBERS_VIEW},
    Role.PROJECT_ADMIN: VIEW | {P.MEMBERS_VIEW, P.MEMBERS_EDIT, P.CONFIGURE},
}


@pytest.fixture
def projects(db):
    rows = [Project(name="A"), Project(name="B")]
    db.add_all(rows)
    db.commit()
    return rows


def join(db, project, account, *roles):
    db.add_all(ProjectMember(project_id=project.id, account_id=account.id, role=r) for r in roles)
    db.commit()


def test_every_role_is_in_the_agreed_table():
    assert set(TABLE) == set(Role) and len(P) == 7


@pytest.mark.parametrize("role", list(Role))
def test_role_grants_exactly_the_agreed_permissions(db, projects, role):
    person = make_account(db, "nv01")
    join(db, projects[0], person, role)
    assert permissions_of(db, person, projects[0].id) == TABLE[role]


def test_system_admin_manages_but_does_not_approve(db, projects):
    boss = make_account(db, "qt01", is_admin=True)
    expected = {P.VIEW, P.MEMBERS_VIEW, P.MEMBERS_EDIT, P.CONFIGURE}
    assert permissions_of(db, boss, projects[0].id) == expected
    join(db, projects[0], boss, Role.BA)
    assert permissions_of(db, boss, projects[0].id) == expected | APPROVER


def test_several_roles_add_up(db, projects):
    person = make_account(db, "nv01")
    join(db, projects[0], person, Role.TESTER, Role.PROJECT_ADMIN)
    expected = TABLE[Role.TESTER] | TABLE[Role.PROJECT_ADMIN]
    assert permissions_of(db, person, projects[0].id) == expected


def test_a_role_stops_at_its_project(db, projects):
    person = make_account(db, "nv01")
    join(db, projects[0], person, Role.TECH_LEAD)
    assert permissions_of(db, person, projects[1].id) == frozenset()


def test_new_account_sees_nothing(db, projects):
    person = make_account(db, "nv01")
    assert [permissions_of(db, person, p.id) for p in projects] == [frozenset()] * 2


def test_unknown_role_in_the_database_grants_nothing(db, projects):
    person = make_account(db, "nv01")
    join(db, projects[0], person, "vai-tro-la")
    assert permissions_of(db, person, projects[0].id) == frozenset()
