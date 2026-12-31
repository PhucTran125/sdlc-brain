from fastapi.testclient import TestClient

from sdlc_brain.db.models import ProjectMember
from sdlc_brain.passwords import hash_password
from sdlc_brain.services.accounts import create_account

PASSWORD = "con mèo trèo cây cau"
HASHED = hash_password(PASSWORD)


def make_account(db, code, *, name=None, is_admin=False):
    account, _ = create_account(db, code=code, name=name or f"Người {code}", is_admin=is_admin)
    account.password_hash = HASHED
    account.temp_password_until = None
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
