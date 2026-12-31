import io

import pytest
from sqlalchemy import select

from sdlc_brain.api.app import create_app
from sdlc_brain.cli import main
from sdlc_brain.db.models import AuditEvent, RawItem, Submission

from .people import join, make_account, sign_in
from .scripts import SAMPLES, scripted
from .test_auth import password_settings


@pytest.fixture
def boss(engine, db, tmp_path):
    app = create_app(password_settings(tmp_path), engine=engine, providers=scripted())
    make_account(db, "qt01", name="Hà", is_admin=True)
    return sign_in(app, "qt01")


def batch(client, db):
    pid = client.post("/api/projects", json={"name": "demo"}).json()["id"]
    join(db, pid, 1, "ba")
    files = {"files": ("intake.md", io.BytesIO((SAMPLES / "intake.md").read_bytes()))}
    [raw] = client.post(f"/api/projects/{pid}/raws", files=files).json()
    body = {"title": "Lô", "raw_ids": [raw["id"]]}
    return client.post(f"/api/projects/{pid}/submissions", json=body).json()


def owners(db):
    db.expire_all()
    return (
        list(db.scalars(select(Submission.created_by_id).order_by(Submission.id))),
        list(db.scalars(select(RawItem.uploaded_by_id).order_by(RawItem.id))),
        set(db.scalars(select(AuditEvent.actor_id))),
    )


def test_new_work_belongs_to_the_account(boss, db):
    sub = batch(boss, db)
    assert (sub["created_by"], sub["created_by_name"]) == ("qt01", "Hà")
    assert owners(db) == ([1], [1], {1})


def test_old_records_keep_the_old_name(boss, db):
    sub = batch(boss, db)
    db.add(Submission(project_id=sub["project_id"], title="cũ", status="error", created_by="gh-an"))
    db.commit()
    old = boss.get("/api/submissions/2").json()
    assert old["created_by_name"] == "gh-an"


@pytest.fixture
def link(engine, monkeypatch, capsys):
    monkeypatch.setattr("sdlc_brain.admin_cli.get_engine", lambda: engine)

    def run(old, code):
        status = main(["link-user", old, code])
        return status, capsys.readouterr().out

    return run


def seed_old(db, pid):
    db.add(Submission(project_id=pid, title="cũ", status="error", created_by="gh-an"))
    db.add(
        RawItem(
            project_id=pid,
            kind="md",
            filename="cu.md",
            sha256="0" * 64,
            storage_uri="x",
            size=1,
            uploaded_by="gh-an",
        )
    )
    db.add(AuditEvent(actor="gh-an", action="raw.upload", subject_type="raw_item", subject_id="9"))
    db.commit()


def test_old_name_is_linked_to_an_account_once(boss, db, link):
    pid = batch(boss, db)["project_id"]
    seed_old(db, pid)
    person = make_account(db, "nv01", name="An")
    status, text = link("gh-an", "NV01")
    assert status == 0 and "3 bản ghi" in text
    assert owners(db) == ([1, person.id], [1, person.id], {1, person.id, None})
    assert boss.get("/api/submissions/2").json()["created_by_name"] == "An"
    assert "0 bản ghi" in link("gh-an", "qt01")[1]
    assert owners(db)[0] == [1, person.id]


@pytest.mark.parametrize("old,code", [("gh-an", "không-có"), ("system", "qt01")])
def test_bad_link_changes_nothing(boss, db, link, old, code):
    seed_old(db, batch(boss, db)["project_id"])
    status, _ = link(old, code)
    assert status == 1 and owners(db)[0] == [1, None]
