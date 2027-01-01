import datetime as dt
import hashlib
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update

from sdlc_brain.api.app import create_app
from sdlc_brain.api.ratelimit import Limiter
from sdlc_brain.db.models import Account, AuthSession
from sdlc_brain.services import accounts
from sdlc_brain.settings import Settings

from .people import PASSWORD, make_account, sign_in
from .scripts import scripted

NEW = "đồng lúa chín vàng ươm"
COOKIE = "kb_session"


def password_settings(tmp_path, **extra):
    base = {
        "raw_store_dir": str(tmp_path),
        "guard_config": None,
        "auth_mode": "password",
        "secret_key": "s" * 40,
        "cookie_secure": False,
    }
    return Settings(**{**base, **extra})


@pytest.fixture
def clock():
    return {"t": 0.0}


@pytest.fixture
def app(engine, db, tmp_path, clock):
    return create_app(
        password_settings(tmp_path),
        engine=engine,
        providers=scripted(),
        limiter=Limiter(clock=lambda: clock["t"]),
    )


def attempt(client, code, password="sai mật khẩu rồi", ip="10.0.0.1"):
    return client.post(
        "/api/auth/login",
        json={"code": code, "password": password},
        headers={"x-forwarded-for": ip},
    )


def test_sign_in_sets_a_cookie_and_tells_who_you_are(app, db):
    make_account(db, "NV01", name="An", is_admin=True)
    client = sign_in(app, " nv01 ")
    assert client.get("/api/auth/me").json() == {
        "code": "NV01",
        "name": "An",
        "is_admin": True,
        "must_change_password": False,
        "auth_mode": "password",
        "ai_mode": "demo",
    }
    stored = db.scalar(select(AuthSession.token_hash))
    token = client.cookies[COOKIE]
    assert stored == hashlib.sha256(token.encode()).hexdigest() and token not in stored
    assert db.scalar(select(Account.last_login_at)) is not None


def test_cookie_flags(engine, db, tmp_path):
    make_account(db, "nv01")
    app = create_app(password_settings(tmp_path, cookie_secure=True), engine=engine)
    reply = TestClient(app).post("/api/auth/login", json={"code": "nv01", "password": PASSWORD})
    flags = reply.headers["set-cookie"].lower()
    assert "httponly" in flags and "samesite=lax" in flags and "secure" in flags
    assert reply.headers["cache-control"] == "no-store"


def test_wrong_code_and_wrong_password_look_the_same(app, db, monkeypatch):
    make_account(db, "nv01")
    calls = []
    real = accounts.verify_password
    monkeypatch.setattr(accounts, "verify_password", lambda *a: calls.append(1) or real(*a))
    client = TestClient(app)
    wrong = attempt(client, "nv01")
    unknown = attempt(client, "nv99")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["detail"] == unknown.json()["detail"]
    assert len(calls) == 2 and COOKIE not in client.cookies


def test_nobody_is_signed_in_by_default(app, db):
    client = TestClient(app)
    assert client.get("/api/auth/me").status_code == 401
    client.cookies.set(COOKIE, "bịa".encode().hex())
    assert client.get("/api/projects").status_code == 401


def test_locked_account_is_told_so_only_with_the_right_password(app, db):
    make_account(db, "nv01")
    db.execute(update(Account).values(is_active=False))
    db.commit()
    client = TestClient(app)
    assert attempt(client, "nv01").status_code == 401
    locked = attempt(client, "nv01", PASSWORD)
    assert locked.status_code == 403 and "khóa" in locked.json()["detail"]


def test_temporary_password_only_opens_the_change_form(app, db):
    _, plain = accounts.create_account(db, code="nv01", name="An")
    db.commit()
    client = sign_in(app, "nv01", plain)
    assert client.get("/api/auth/me").json()["must_change_password"] is True
    blocked = client.get("/api/projects")
    assert blocked.status_code == 403 and blocked.json()["code"] == "password_change_required"
    done = client.post("/api/auth/password", json={"current": plain, "new": NEW})
    assert done.status_code == 204
    assert client.get("/api/projects").status_code == 200
    assert client.get("/api/auth/me").json()["must_change_password"] is False


def test_expired_temporary_password_is_refused(app, db):
    _, plain = accounts.create_account(db, code="nv01", name="An")
    db.execute(update(Account).values(temp_password_until=func.now() - dt.timedelta(minutes=1)))
    db.commit()
    late = attempt(TestClient(app), "nv01", plain)
    assert late.status_code == 403 and "hết hạn" in late.json()["detail"]


def test_changing_password_closes_every_other_session(app, db):
    make_account(db, "nv01")
    here, there = sign_in(app, "nv01"), sign_in(app, "nv01")
    reply = here.post("/api/auth/password", json={"current": PASSWORD, "new": NEW})
    assert reply.status_code == 204
    assert here.get("/api/auth/me").status_code == 200
    assert there.get("/api/auth/me").status_code == 401
    assert attempt(TestClient(app), "nv01", PASSWORD).status_code == 401
    sign_in(app, "nv01", NEW)


@pytest.mark.parametrize(
    "current,new,status",
    [("sai mật khẩu rồi", NEW, 403), (PASSWORD, PASSWORD, 422), (PASSWORD, "ngắn", 422)],
)
def test_bad_password_change_keeps_everything(app, db, current, new, status):
    make_account(db, "nv01")
    client = sign_in(app, "nv01")
    reply = client.post("/api/auth/password", json={"current": current, "new": new})
    assert reply.status_code == status
    assert client.get("/api/auth/me").status_code == 200
    sign_in(app, "nv01")


def test_signing_out_kills_the_session_itself(app, db):
    make_account(db, "nv01")
    client = sign_in(app, "nv01")
    token = client.cookies[COOKIE]
    assert client.post("/api/auth/logout").status_code == 204
    thief = TestClient(app)
    thief.cookies.set(COOKIE, token)
    assert thief.get("/api/auth/me").status_code == 401


def test_session_ends_after_eight_hours(app, db):
    make_account(db, "nv01")
    client = sign_in(app, "nv01")
    left = db.scalar(select(AuthSession.expires_at)) - dt.datetime.now(dt.UTC)
    assert dt.timedelta(hours=7, minutes=59) < left <= dt.timedelta(hours=8)
    db.execute(update(AuthSession).values(expires_at=func.now() - dt.timedelta(seconds=1)))
    db.commit()
    assert client.get("/api/auth/me").status_code == 401


@pytest.mark.parametrize("code", ["nv01", "không-có"])
def test_eleventh_try_waits_whether_or_not_the_code_exists(app, db, clock, code):
    make_account(db, "nv01")
    make_account(db, "nv02")
    client = TestClient(app)
    codes = [attempt(client, code).status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]
    blocked = attempt(client, code.upper(), PASSWORD)
    assert blocked.status_code == 429 and int(blocked.headers["retry-after"]) > 60
    assert attempt(client, "nv02", PASSWORD).status_code == 200
    assert attempt(client, "nv01", PASSWORD, ip="10.0.0.2").status_code == 200
    clock["t"] = 901.0
    assert attempt(client, "nv01", PASSWORD).status_code == 200


def test_changing_address_does_not_help_guessing_one_code(app, db):
    make_account(db, "nv01")
    client = TestClient(app)
    codes = [attempt(client, "nv01", ip=f"10.0.1.{n}").status_code for n in range(51)]
    assert codes == [401] * 50 + [429]


def test_one_address_cannot_try_codes_forever(app, db, monkeypatch):
    monkeypatch.setattr(accounts, "verify_password", lambda *a: False)
    client = TestClient(app)
    codes = [attempt(client, f"x{n}").status_code for n in range(301)]
    assert codes == [401] * 300 + [429]


def test_limiter_forgets_old_keys(clock):
    limiter = Limiter(clock=lambda: clock["t"])
    for n in range(20_000):
        limiter.retry_after(("login", str(n)), 10, 900)
    clock["t"] = 1000.0
    limiter.retry_after(("login", "mới"), 10, 900)
    assert len(limiter) < 10_000


def test_limiter_window_slides(clock):
    limiter = Limiter(clock=lambda: clock["t"])
    key = ("a", "ip")
    assert [limiter.retry_after(key, 2, 10) for _ in range(2)] == [None, None]
    assert limiter.retry_after(key, 2, 10) is not None
    clock["t"] = 11.0
    assert limiter.retry_after(key, 2, 10) is None


def test_rate_limit_can_be_disabled(engine, db, tmp_path):
    client = TestClient(create_app(password_settings(tmp_path, rate_limit=False), engine=engine))
    assert {attempt(client, "nv01").status_code for _ in range(12)} == {401}


def test_password_mode_needs_a_secret_key(engine, tmp_path):
    with pytest.raises(RuntimeError, match="KB_SECRET_KEY"):
        create_app(password_settings(tmp_path, secret_key="ngắn"), engine=engine)


def test_dev_mode_needs_no_sign_in_and_makes_one_account(engine, db, tmp_path):
    app = create_app(Settings(raw_store_dir=str(tmp_path), guard_config=None), engine=engine)
    with ThreadPoolExecutor(10) as pool:
        replies = list(pool.map(lambda _: TestClient(app).get("/api/auth/me"), range(10)))
    assert {r.status_code for r in replies} == {200}
    assert replies[0].json()["code"] == "dev-ba" and replies[0].json()["is_admin"] is True
    assert db.scalar(select(func.count()).select_from(Account)) == 1
    assert (
        TestClient(app)
        .post("/api/auth/login", json={"code": "dev-ba", "password": "x"})
        .status_code
        == 409
    )


def test_list_settings_accept_comma_or_json(monkeypatch):
    monkeypatch.setenv("KB_ALLOWED_ORIGINS", "https://a.test, https://b.test ,")
    assert Settings().allowed_origins == ["https://a.test", "https://b.test"]
    monkeypatch.setenv("KB_ALLOWED_ORIGINS", '["https://c.test"]')
    assert Settings().allowed_origins == ["https://c.test"]
    monkeypatch.setenv("KB_ALLOWED_ORIGINS", "")
    assert Settings().allowed_origins == []


def test_dev_mode_refuses_a_database_with_real_users(engine, app, db, tmp_path):
    make_account(db, "nv01")
    dev = TestClient(
        create_app(Settings(raw_store_dir=str(tmp_path), guard_config=None), engine=engine)
    )
    assert dev.get("/api/projects").status_code == 200
    sign_in(app, "nv01")
    refused = dev.get("/api/projects")
    assert refused.status_code == 503 and "KB_AUTH_MODE=password" in refused.json()["detail"]


def test_odd_input_is_a_client_error_not_a_crash(app, db):
    client = TestClient(app, raise_server_exceptions=False)
    assert attempt(client, "nv\x0001").status_code in {401, 422}
    make_account(db, "nv01")
    signed = sign_in(app, "nv01")
    assert signed.get("/api/projects/99999999999999999999").status_code in {404, 422}
