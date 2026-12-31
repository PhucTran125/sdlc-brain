import logging
import threading

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sdlc_brain.api.app import create_app
from sdlc_brain.cli import main
from sdlc_brain.db.models import Account, AuditEvent
from sdlc_brain.services.accounts import AccountError, by_code, dev_account, update_account

from .people import PASSWORD, make_account, sign_in
from .scripts import scripted
from .test_auth import attempt, password_settings


@pytest.fixture
def app(engine, db, tmp_path):
    return create_app(password_settings(tmp_path), engine=engine, providers=scripted())


@pytest.fixture
def boss(app, db):
    make_account(db, "qt01", name="Quản trị", is_admin=True)
    return sign_in(app, "qt01")


def test_only_system_admins_manage_accounts(app, db, boss):
    other = make_account(db, "nv01")
    client = sign_in(app, "nv01")
    replies = [
        client.get("/api/accounts"),
        client.post("/api/accounts", json={"code": "nv02", "name": "B"}),
        client.patch(f"/api/accounts/{other.id}", json={"is_admin": True}),
        client.post(f"/api/accounts/{other.id}/reset-password"),
    ]
    assert [r.status_code for r in replies] == [403] * 4
    assert db.scalar(select(func.count()).select_from(Account)) == 2


def test_new_account_signs_in_with_the_password_shown_once(app, boss):
    made = boss.post("/api/accounts", json={"code": " 00123 ", "name": "An"})
    assert made.status_code == 201 and made.headers["cache-control"] == "no-store"
    body = made.json()
    assert body["account"]["code"] == "00123" and body["account"]["must_change_password"] is True
    client = sign_in(app, "00123", body["temporary_password"])
    assert client.get("/api/auth/me").json()["name"] == "An"
    listed = boss.get("/api/accounts").json()
    assert [a["code"] for a in listed] == ["00123", "qt01"]
    assert body["temporary_password"] not in str(listed) and "argon2" not in str(listed)


def test_duplicate_or_unusable_code_is_explained(boss):
    assert boss.post("/api/accounts", json={"code": "QT01", "name": "B"}).status_code == 409
    assert boss.post("/api/accounts", json={"code": "nv 01", "name": "B"}).status_code == 422
    assert boss.post("/api/accounts", json={"code": "nv01", "name": "  "}).status_code == 422
    assert boss.patch("/api/accounts/999", json={"name": "B"}).status_code == 404


def test_locking_or_resetting_ends_open_sessions_at_once(app, db, boss):
    person = make_account(db, "nv01")
    client = sign_in(app, "nv01")
    assert boss.patch(f"/api/accounts/{person.id}", json={"is_active": False}).status_code == 200
    assert client.get("/api/projects").status_code == 401
    assert attempt(client, "nv01", PASSWORD).status_code == 403
    assert boss.patch(f"/api/accounts/{person.id}", json={"is_active": True}).status_code == 200
    client = sign_in(app, "nv01")
    reset = boss.post(f"/api/accounts/{person.id}/reset-password").json()
    assert client.get("/api/projects").status_code == 401
    assert attempt(client, "nv01", PASSWORD).status_code == 401
    sign_in(app, "nv01", reset["temporary_password"])


@pytest.mark.parametrize("change", [{"is_active": False}, {"is_admin": False}])
def test_last_working_admin_cannot_be_removed(db, boss, change):
    [me] = boss.get("/api/accounts").json()
    refused = boss.patch(f"/api/accounts/{me['id']}", json=change)
    assert refused.status_code == 409 and "quản trị" in refused.json()["detail"]
    second = make_account(db, "qt02", is_admin=True)
    assert boss.patch(f"/api/accounts/{second.id}", json=change).status_code == 200
    assert boss.patch(f"/api/accounts/{me['id']}", json=change).status_code == 409


def test_leftover_dev_admin_does_not_count_as_a_working_admin(db, boss):
    dev_account(db, "dev-ba")
    db.commit()
    me = next(a for a in boss.get("/api/accounts").json() if a["code"] == "qt01")
    assert boss.patch(f"/api/accounts/{me['id']}", json={"is_admin": False}).status_code == 409


def test_two_admins_removing_each_other_leave_one(engine, db):
    ids = [make_account(db, code, is_admin=True).id for code in ("qt01", "qt02")]
    gate, outcomes = threading.Barrier(2), []

    def demote(ident):
        with Session(engine) as session:
            gate.wait()
            try:
                update_account(session, session.get(Account, ident), is_admin=False)
                session.commit()
                outcomes.append("ok")
            except AccountError:
                session.rollback()
                outcomes.append("refused")

    threads = [threading.Thread(target=demote, args=(i,)) for i in ids]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(outcomes) == ["ok", "refused"]
    assert db.scalar(select(func.count()).where(Account.is_admin)) == 1


def test_passwords_never_reach_logs_or_audit(app, db, boss, caplog):
    with caplog.at_level(logging.DEBUG):
        made = boss.post("/api/accounts", json={"code": "nv01", "name": "An"}).json()
        reset = boss.post(f"/api/accounts/{made['account']['id']}/reset-password").json()
        sign_in(app, "nv01", reset["temporary_password"])
    secrets = [made["temporary_password"], reset["temporary_password"]]
    events = db.scalars(select(AuditEvent)).all()
    assert [e.action for e in events] == ["account.create", "account.reset_password"]
    assert all(e.actor == "qt01" for e in events)
    written = caplog.text + str([e.detail for e in events])
    assert not any(s in written for s in secrets)


@pytest.fixture
def cli(engine, db, monkeypatch, capsys):
    monkeypatch.setattr("sdlc_brain.admin_cli.get_engine", lambda: engine)

    def run(*args):
        code = main(list(args))
        return code, capsys.readouterr().out

    return run


def shown_password(text):
    return text.split("Mật khẩu tạm: ")[1].split()[0]


def test_first_admin_is_made_from_the_command_line(app, db, cli):
    code, first = cli("create-admin", "00123", "--name", "An")
    assert code == 0
    client = sign_in(app, "00123", shown_password(first))
    assert client.get("/api/auth/me").json()["is_admin"] is True


def test_same_command_rescues_a_locked_admin(app, db, cli):
    _, first = cli("create-admin", "00123", "--name", "An")
    account = by_code(db, "00123")
    account.is_active = account.is_admin = False
    db.commit()
    code, second = cli("create-admin", "00123")
    assert code == 0 and db.scalar(select(func.count()).select_from(Account)) == 1
    client = sign_in(app, "00123", shown_password(second))
    assert attempt(client, "00123", shown_password(first)).status_code == 401
    db.expire_all()
    assert by_code(db, "00123").is_admin and by_code(db, "00123").is_active


def test_new_admin_needs_a_name(cli, db):
    code, _ = cli("create-admin", "00123")
    assert code == 1 and db.scalar(select(func.count()).select_from(Account)) == 0
