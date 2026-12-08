"""Cấu hình LLM: profile, khóa API (mã hóa, chỉ ghi), vai trò, kiểm tra kết nối, thẩm định."""

from __future__ import annotations

import time
from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import models as tables
from ..db import queue
from ..llm import LLMError, complete_model
from ..llm import Request as LlmRequest
from ..llm.schema import strict_schema
from ..services import llm_settings as svc
from ..services.llm_status import agent_statuses
from ..services.qualify import Builder
from ..settings import Settings
from ..vault import VaultError
from .auth import is_admin
from .deps import GuardDep, SessionDep, SettingsDep, UserDep
from .problems import Problem
from .ratelimit import WriteLimit, limit
from .schemas_llm import (
    AgentStatusOut,
    LlmSettingsOut,
    ProfileCreate,
    ProfileIn,
    ProfileOut,
    QualificationOut,
    RolesIn,
    StatusOut,
    TestOut,
)


def forget_status(request: Request) -> Iterator[None]:
    yield
    if request.method != "GET":
        request.app.state.status_cache.clear()


router = APIRouter(prefix="/api/llm", dependencies=[GuardDep, WriteLimit, Depends(forget_status)])


def admin_only(settings: SettingsDep, user: UserDep) -> str:
    if not is_admin(settings, user):
        raise Problem(403, "Chỉ quản trị viên được đổi cấu hình LLM")
    return user


AdminDep = Annotated[str, Depends(admin_only)]


class Ping(BaseModel):
    ok: bool


def _out(row: tables.LlmProfileRow) -> ProfileOut:
    values = {name: getattr(row, name) for name in ProfileOut.model_fields if name != "key"}
    return ProfileOut(key=svc.key_state(row), **values)


def _audit(session: Session, user: str, action: str, subject: str, **detail: object) -> None:
    session.add(
        tables.AuditEvent(
            actor=user, action=action, subject_type="llm", subject_id=subject, detail=detail
        )
    )


def _latest_qualifications(session: Session) -> list[tables.LlmQualification]:
    rows = session.execute(
        select(tables.LlmQualification).order_by(tables.LlmQualification.id.desc())
    ).scalars()
    seen: dict[tuple[str, str], tables.LlmQualification] = {}
    for row in rows:
        seen.setdefault((row.profile, row.role), row)
    return list(seen.values())


def _qualify_jobs(session: Session) -> tuple[bool, str | None]:
    jobs = list(
        session.execute(
            select(tables.Job)
            .where(tables.Job.kind == "qualify")
            .order_by(tables.Job.id.desc())
            .limit(5)
        ).scalars()
    )
    pending = any(j.status in {"queued", "running"} for j in jobs)
    last = jobs[0] if jobs else None
    error = last.last_error if last and last.status == "dead" else None
    return pending, error


def _snapshot(session: Session, settings: Settings, user: str) -> LlmSettingsOut:
    config, source = svc.effective_config(session, settings)
    pending, error = _qualify_jobs(session)
    rows = svc.profile_rows(session)
    chosen = svc.current_setting(session) if source == "db" else None
    return LlmSettingsOut(
        source=source,
        demo_mode=bool(settings.demo_replay),
        in_container=settings.in_container,
        can_store_keys=bool(settings.secret_key and len(settings.secret_key) >= 32),
        is_admin=is_admin(settings, user),
        profiles=[_out(r) for r in rows],
        extractor=config.roles.get("extractor"),
        guard_llm=config.roles.get("guard_llm"),
        light=config.roles.get("light"),
        local_only=chosen.local_only if chosen else config.policy.local_only,
        qualifications=[
            QualificationOut.model_validate(q) for q in _latest_qualifications(session)
        ],
        qualify_pending=pending,
        qualify_error=error,
    )


@router.get("", response_model=LlmSettingsOut)
def read_settings(session: SessionDep, settings: SettingsDep, user: UserDep) -> LlmSettingsOut:
    try:
        return _snapshot(session, settings, user)
    except LLMError as exc:
        raise Problem(500, f"cấu hình LLM lỗi: {exc}") from exc


@router.get("/status", response_model=StatusOut)
def read_status(
    request: Request, session: SessionDep, settings: SettingsDep, user: UserDep
) -> StatusOut:
    if bool(settings.demo_replay):
        return StatusOut(demo_mode=True, agents=[])
    try:
        found = agent_statuses(
            session, settings, request.app.state.build_provider, request.app.state.status_cache
        )
    except LLMError as exc:
        raise Problem(500, f"cấu hình LLM lỗi: {exc}") from exc
    return StatusOut(demo_mode=False, agents=[AgentStatusOut(**vars(a)) for a in found])


def _store(
    session: Session,
    settings: Settings,
    user: str,
    name: str,
    body: ProfileIn,
) -> tables.LlmProfileRow:
    fields = body.model_dump(exclude={"api_key", "clear_key"})
    try:
        row = svc.save_profile(
            session, settings, name, fields, api_key=body.api_key, clear_key=body.clear_key
        )
    except (svc.SettingsError, VaultError) as exc:
        raise Problem(422, str(exc)) from exc
    _audit(
        session,
        user,
        "llm.profile.save",
        name,
        adapter=body.adapter,
        model=body.model,
        key_changed=bool(body.api_key) or body.clear_key,
    )
    return row


@router.post("/profiles", status_code=201, response_model=ProfileOut)
def create_profile(
    body: ProfileCreate, session: SessionDep, settings: SettingsDep, user: AdminDep
) -> ProfileOut:
    if session.get(tables.LlmProfileRow, body.name) is not None:
        raise Problem(409, "Tên profile đã tồn tại")
    return _out(_store(session, settings, user, body.name, body))


@router.put("/profiles/{name}", response_model=ProfileOut)
def update_profile(
    name: str, body: ProfileIn, session: SessionDep, settings: SettingsDep, user: AdminDep
) -> ProfileOut:
    if session.get(tables.LlmProfileRow, name) is None:
        raise Problem(404, "Không có profile")
    return _out(_store(session, settings, user, name, body))


@router.delete("/profiles/{name}", status_code=204)
def delete_profile(name: str, session: SessionDep, user: AdminDep) -> None:
    try:
        svc.delete_profile(session, name)
    except svc.SettingsError as exc:
        raise Problem(409, str(exc)) from exc
    _audit(session, user, "llm.profile.delete", name)


@router.put("/roles", response_model=LlmSettingsOut)
def set_roles(
    body: RolesIn, session: SessionDep, settings: SettingsDep, user: AdminDep
) -> LlmSettingsOut:
    roles = {"extractor": body.extractor, "guard_llm": body.guard_llm, "light": body.light}
    try:
        svc.set_roles(session, roles, body.local_only, user)  # type: ignore[arg-type]
    except svc.SettingsError as exc:
        raise Problem(422, str(exc)) from exc
    _audit(
        session,
        user,
        "llm.roles",
        "roles",
        local_only=body.local_only,
        **{k: v for k, v in roles.items() if v},
    )
    return _snapshot(session, settings, user)


@router.post("/import", response_model=LlmSettingsOut)
def import_from_file(session: SessionDep, settings: SettingsDep, user: AdminDep) -> LlmSettingsOut:
    try:
        count = svc.import_file(session, settings, user)
    except (svc.SettingsError, LLMError) as exc:
        raise Problem(409, str(exc)) from exc
    _audit(session, user, "llm.import", "file", profiles=count)
    return _snapshot(session, settings, user)


LOCAL_HOSTS = ("localhost", "127.0.0.1")


def _clean(message: str, secret: str | None) -> str:
    text = message.replace(secret, "***") if secret else message
    return text[:400]


def _container_hint(settings: Settings, base_url: str | None) -> str:
    if settings.in_container and base_url and any(h in base_url for h in LOCAL_HOSTS):
        return (
            " Ứng dụng đang chạy trong Docker: trong container, localhost là chính container,"
            " hãy dùng host.docker.internal thay cho localhost."
        )
    return ""


@router.post(
    "/profiles/{name}/test",
    response_model=TestOut,
    dependencies=[Depends(limit("llm-test", 10, 60))],
)
def test_profile(
    name: str, request: Request, session: SessionDep, settings: SettingsDep, user: AdminDep
) -> TestOut:
    row = session.get(tables.LlmProfileRow, name)
    if row is None:
        raise Problem(404, "Không có profile")
    build: Builder = request.app.state.build_provider
    secret: str | None = None
    started = time.perf_counter()
    try:
        config, _ = svc.effective_config(session, settings)
        profile = svc.row_to_profile(row, settings.secret_key)
        secret = profile.api_key
        provider = build(profile, config)
        reply = provider.complete(
            LlmRequest(system="Bạn là bộ kiểm tra kết nối.", user="Trả lời: ok", max_tokens=2048)
        )
    except (LLMError, VaultError) as exc:
        return TestOut(
            ok=False,
            latency_ms=round((time.perf_counter() - started) * 1000),
            structured_ok=None,
            model=None,
            error=_clean(str(exc), secret) + _container_hint(settings, row.base_url),
        )
    latency = round((time.perf_counter() - started) * 1000)
    structured: bool | None = None
    error: str | None = None
    if profile.capabilities.structured_output != "none":
        try:
            complete_model(
                provider,
                LlmRequest(
                    system="Trả về JSON.",
                    user='Trả về {"ok": true}',
                    schema=strict_schema(Ping),
                    max_tokens=2048,
                ),
                Ping,
            )
            structured = True
        except LLMError as exc:
            structured = False
            error = _clean(f"Kết nối được nhưng đầu ra có cấu trúc lỗi: {exc}", secret)
    _audit(session, user, "llm.test", name, ok=True)
    return TestOut(
        ok=True,
        latency_ms=latency,
        structured_ok=structured,
        model=reply.model or profile.model,
        error=error,
    )


@router.post(
    "/qualify",
    status_code=202,
    response_model=LlmSettingsOut,
    dependencies=[Depends(limit("llm-qualify", 3, 3600))],
)
def qualify(session: SessionDep, settings: SettingsDep, user: AdminDep) -> LlmSettingsOut:
    if settings.demo_replay:
        raise Problem(409, "Đang ở chế độ demo: tắt KB_DEMO_REPLAY để thẩm định model thật")
    config, _ = svc.effective_config(session, settings)
    if "guard_llm" not in config.roles:
        raise Problem(422, "Chưa gán profile cho vai trò guard_llm")
    pending, _ = _qualify_jobs(session)
    if pending:
        raise Problem(409, "Đang có một lượt thẩm định chạy")
    queue.enqueue(session, "qualify", {"requested_by": user}, max_attempts=1)
    _audit(session, user, "llm.qualify", config.roles["guard_llm"])
    return _snapshot(session, settings, user)
