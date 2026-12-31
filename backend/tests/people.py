from fastapi.testclient import TestClient

from sdlc_brain.db.models import Account, ProjectMember
from sdlc_brain.passwords import hash_password
from sdlc_brain.services.accounts import code_key, search_text

PASSWORD = "con mèo trèo cây cau"
HASHED = hash_password(PASSWORD)


def make_account(db, code, *, name=None, is_admin=False):
    shown = name or f"Người {code}"
    account = Account(
        code=code,
        code_key=code_key(code),
        name=shown,
        search_key=search_text(f"{code} {shown}"),
        password_hash=HASHED,
        is_admin=is_admin,
        is_active=True,
    )
    db.add(account)
    db.commit()
    return account


def join(db, project_id, account_id, *roles):
    db.add_all(ProjectMember(project_id=project_id, account_id=account_id, role=r) for r in roles)
    db.commit()


def sign_in(app, code, password=PASSWORD):
    client = TestClient(app)
    reply = client.post("/api/auth/login", json={"code": code, "password": password})
    assert reply.status_code == 200, reply.text
    return client
