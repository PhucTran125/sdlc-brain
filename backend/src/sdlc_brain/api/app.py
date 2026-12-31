"""Ứng dụng FastAPI: dựng phụ thuộc, route, lỗi RFC 9457, id yêu cầu và log."""

from __future__ import annotations

import logging
import threading
import time
import uuid
from collections.abc import Awaitable, Callable

import httpx
from fastapi import FastAPI, Request, Response
from sqlalchemy import Engine
from sqlalchemy.orm import sessionmaker

from ..db.session import get_engine
from ..logging_setup import configure_logging
from ..services.git_access import HostFactory, default_hosts
from ..services.providers import ProviderFactory, server_factory
from ..settings import Settings, get_settings
from ..store import LocalRawStore, RawStore
from ..telemetry import configure_tracing
from . import (
    health,
    problems,
    routes_accounts,
    routes_auth,
    routes_git,
    routes_members,
    routes_projects,
    routes_submissions,
)
from .git_turn import SLOTS
from .ratelimit import Limiter

log = logging.getLogger("sdlc_brain.api")


def create_app(
    settings: Settings | None = None,
    *,
    engine: Engine | None = None,
    store: RawStore | None = None,
    providers: ProviderFactory | None = None,
    hosts: HostFactory | None = None,
    sse_interval: float = 1.0,
    limiter: Limiter | None = None,
    git_transport: httpx.BaseTransport | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    if issues := settings.problems():
        raise RuntimeError("Cấu hình chưa an toàn để chạy: " + "; ".join(issues))
    configure_logging(settings.log_level)
    configure_tracing(settings.otlp_endpoint)
    app = FastAPI(title="SDLC Brain API", version="0.1.0", responses=problems.declared_errors())
    db_engine = engine or get_engine(settings.database_url)
    app.state.settings = settings
    app.state.sessions = sessionmaker(bind=db_engine, expire_on_commit=False)
    app.state.store = store or LocalRawStore(settings.raw_store_dir)
    app.state.providers = providers or server_factory(settings)
    app.state.limiter = limiter if limiter is not None else Limiter()
    app.state.sse_interval = sse_interval
    app.state.git_transport = git_transport
    app.state.git_slots = threading.BoundedSemaphore(SLOTS)
    app.state.hosts = hosts or default_hosts(settings, git_transport)
    problems.install(app)

    @app.middleware("http")
    async def request_context(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
        started = time.perf_counter()
        response = await call_next(request)
        response.headers["x-request-id"] = request_id
        response.headers["x-content-type-options"] = "nosniff"
        response.headers["referrer-policy"] = "no-referrer"
        response.headers.setdefault("cache-control", "no-store")
        log.info(
            "request",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "ms": round((time.perf_counter() - started) * 1000),
            },
        )
        return response

    app.include_router(health.router)
    app.include_router(routes_projects.router)
    app.include_router(routes_members.router)
    app.include_router(routes_auth.router)
    app.include_router(routes_accounts.router)
    app.include_router(routes_submissions.router)
    app.include_router(routes_git.router)
    return app
