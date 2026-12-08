"""Ứng dụng FastAPI: dựng phụ thuộc, route, lỗi RFC 9457, id yêu cầu và log."""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Awaitable, Callable

import httpx
from fastapi import FastAPI, Request, Response
from sqlalchemy import Engine
from sqlalchemy.orm import sessionmaker

from ..db.session import get_engine
from ..llm import build_provider
from ..logging_setup import configure_logging
from ..services.llm_status import StatusCache
from ..services.mr import HostFactory, default_hosts
from ..services.providers import ProviderFactory, config_factory
from ..services.qualify import Builder
from ..settings import Settings, get_settings
from ..store import LocalRawStore, RawStore
from ..telemetry import configure_tracing
from . import health, problems, routes_auth, routes_llm, routes_projects, routes_submissions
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
    build: Builder = build_provider,
    oauth_transport: httpx.BaseTransport | None = None,
    limiter: Limiter | None = None,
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
    app.state.providers = providers
    app.state.build_provider = build
    app.state.oauth_transport = oauth_transport
    app.state.limiter = limiter or Limiter()
    app.state.status_cache = StatusCache()
    app.state.sse_interval = sse_interval
    app.state.hosts = hosts or default_hosts(settings)
    if providers is None:
        app.state.providers = _lazy_factory(settings, db_engine)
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
    app.include_router(routes_auth.router)
    app.include_router(routes_llm.router)
    app.include_router(routes_submissions.router)
    return app


def _lazy_factory(settings: Settings, engine: Engine) -> ProviderFactory | None:
    try:
        return config_factory(settings, engine)
    except Exception:  # noqa: BLE001
        log.warning("chưa đọc được cấu hình LLM; ảnh sẽ không được đọc khi upload")
        return None
