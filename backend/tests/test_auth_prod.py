import httpx
import pytest
from fastapi.testclient import TestClient

from sdlc_brain.api.app import create_app
from sdlc_brain.api.auth import COOKIE, verify
from sdlc_brain.api.ratelimit import Limiter
from sdlc_brain.settings import Settings

from .scripts import scripted

KEY = "k" * 32


def oauth_settings(tmp_path, **extra):
    base = {
        "raw_store_dir": str(tmp_path),
        "guard_config": None,
        "llm_config": "none",
        "auth_mode": "oauth",
        "session_key": KEY,
        "secret_key": "s" * 40,
        "oauth_client_id": "cid",
        "oauth_client_secret": "csecret",
        "public_url": "https://kb.example.com",
        "admins": ["boss"],
        "allowed_users": ["Staff"],
        "cookie_secure": False,
    }
    return Settings(**{**base, **extra})


def github(login):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/login/oauth/access_token":
            return httpx.Response(200, json={"access_token": "tok"})
        assert request.headers["authorization"] == "Bearer tok"
        return httpx.Response(200, json={"login": login})

    return httpx.MockTransport(handler)


def app_for(engine, settings, login="boss"):
    app = create_app(settings, engine=engine, providers=scripted(), oauth_transport=github(login))
    return TestClient(app, follow_redirects=False)


def sign_in(client):
    start = client.get("/api/auth/login")
    assert start.status_code == 307 and "client_id=cid" in start.headers["location"]
    state = client.cookies.get("kb_oauth_state")
    return client.get("/api/auth/callback", params={"code": "c", "state": state})


def test_unsafe_oauth_config_is_refused_at_startup(engine, tmp_path):
    bad = Settings(raw_store_dir=str(tmp_path), auth_mode="oauth", session_key="short")
    with pytest.raises(RuntimeError) as exc:
        create_app(bad, engine=engine, providers=scripted())
    for hint in (
        "KB_SESSION_KEY",
        "KB_OAUTH_CLIENT_ID",
        "KB_PUBLIC_URL",
        "KB_ADMINS",
        "KB_SECRET_KEY",
    ):
        assert hint in str(exc.value)


def test_login_flow_sets_signed_cookie_and_me(engine, db, tmp_path):
    client = app_for(engine, oauth_settings(tmp_path))
    assert client.get("/api/auth/me").status_code == 401
    done = sign_in(client)
    assert done.status_code == 303 and done.headers["location"] == "/"
    assert verify(client.cookies[COOKIE], KEY) == "boss"
    me = client.get("/api/auth/me").json()
    assert me == {"user": "boss", "is_admin": True, "auth_mode": "oauth"}
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_allowed_user_is_not_admin_and_case_insensitive(engine, db, tmp_path):
    client = app_for(engine, oauth_settings(tmp_path), login="staff")
    assert sign_in(client).status_code == 303
    assert client.get("/api/auth/me").json()["is_admin"] is False


def test_unknown_account_is_rejected(engine, db, tmp_path):
    client = app_for(engine, oauth_settings(tmp_path), login="stranger")
    denied = sign_in(client)
    assert denied.status_code == 403 and COOKIE not in client.cookies


def test_callback_requires_matching_state(engine, db, tmp_path):
    client = app_for(engine, oauth_settings(tmp_path))
    client.get("/api/auth/login")
    forged = client.get("/api/auth/callback", params={"code": "c", "state": "khac"})
    assert forged.status_code == 400
    assert client.get("/api/auth/callback", params={"code": "c"}).status_code == 400


def test_login_is_unavailable_in_dev_mode(engine, db, tmp_path):
    client = TestClient(
        create_app(Settings(raw_store_dir=str(tmp_path), guard_config=None), engine=engine),
        follow_redirects=False,
    )
    assert client.get("/api/auth/login").status_code == 409
    assert client.get("/api/auth/me").json()["auth_mode"] == "dev"


def test_cookie_flags(engine, db, tmp_path):
    client = app_for(engine, oauth_settings(tmp_path, cookie_secure=True))
    start = client.get("/api/auth/login")
    flags = start.headers["set-cookie"].lower()
    assert "httponly" in flags and "samesite=lax" in flags and "secure" in flags


def test_rate_limit_returns_429_with_retry_after(engine, db, tmp_path):
    now = {"t": 0.0}
    limiter = Limiter(clock=lambda: now["t"])
    settings = Settings(raw_store_dir=str(tmp_path), guard_config=None, llm_config="none")
    client = TestClient(create_app(settings, engine=engine, providers=scripted(), limiter=limiter))
    codes = [client.post("/api/llm/profiles/zz/test").status_code for _ in range(11)]
    assert codes[:10] == [404] * 10 and codes[10] == 429
    last = client.post("/api/llm/profiles/zz/test")
    assert last.headers["content-type"].startswith("application/problem+json")
    assert int(last.headers["retry-after"]) >= 1
    now["t"] = 120.0
    assert client.post("/api/llm/profiles/zz/test").status_code == 404


def test_rate_limit_can_be_disabled(engine, db, tmp_path):
    settings = Settings(
        raw_store_dir=str(tmp_path), guard_config=None, llm_config="none", rate_limit=False
    )
    client = TestClient(create_app(settings, engine=engine, providers=scripted()))
    assert {client.post("/api/llm/profiles/zz/test").status_code for _ in range(15)} == {404}


def test_limiter_window_slides():
    now = {"t": 0.0}
    limiter = Limiter(clock=lambda: now["t"])
    key = ("a", "ip")
    assert [limiter.retry_after(key, 2, 10) for _ in range(2)] == [None, None]
    assert limiter.retry_after(key, 2, 10) is not None
    now["t"] = 11.0
    assert limiter.retry_after(key, 2, 10) is None
    assert limiter.retry_after(("b", "ip"), 1, 5) is None


def test_list_settings_accept_comma_or_json(monkeypatch):
    monkeypatch.setenv("KB_ADMINS", "an, binh ,")
    monkeypatch.setenv("KB_ALLOWED_USERS", '["cuong", "dung"]')
    monkeypatch.setenv("KB_ALLOWED_ORIGINS", "")
    settings = Settings()
    assert settings.admins == ["an", "binh"]
    assert settings.allowed_users == ["cuong", "dung"]
    assert settings.allowed_origins == []
