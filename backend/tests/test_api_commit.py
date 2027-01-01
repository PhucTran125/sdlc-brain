"""Câu trả lời chỉ được gửi sau khi dữ liệu đã ghi xong."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from sdlc_brain.api.app import create_app
from sdlc_brain.db.models import AuthSession

from .people import PASSWORD, make_account
from .scripts import scripted
from .test_auth import password_settings

LOGIN = {"code": "nv01", "password": PASSWORD}


class Watched:
    def __init__(self, app, look):
        self.app = app
        self.look = look
        self.seen = []

    async def __call__(self, scope, receive, send):
        async def note(message):
            if message["type"] == "http.response.start":
                self.seen.append(self.look())
            await send(message)

        await self.app(scope, receive, note)


class BrokenSession(Session):
    def commit(self):
        raise OperationalError("COMMIT", None, Exception("mất kết nối"))


@pytest.fixture
def app(engine, db, tmp_path):
    make_account(db, "nv01")
    return create_app(password_settings(tmp_path), engine=engine, providers=scripted())


def test_changes_are_saved_before_the_answer_leaves(app, engine):
    def sessions():
        with Session(engine) as other:
            return other.scalar(select(func.count()).select_from(AuthSession))

    watched = Watched(app, sessions)
    assert TestClient(watched).post("/api/auth/login", json=LOGIN).status_code == 200
    assert watched.seen == [1]


def test_failed_save_is_not_reported_as_done(app, engine):
    app.state.sessions = sessionmaker(bind=engine, class_=BrokenSession, expire_on_commit=False)
    client = TestClient(app, raise_server_exceptions=False)
    reply = client.post("/api/auth/login", json=LOGIN)
    assert reply.status_code == 500 and "set-cookie" not in reply.headers
