"""Dự án, file thô và bài nộp."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import models as tables
from ..ingest import UploadRejected
from ..llm import LLMError, LLMProvider, Meter
from ..services.ingest import ingest_raw
from ..services.providers import ProviderFactory
from ..services.submissions import SubmissionError, create_submission
from ..settings import Settings
from ..store import RawStore
from .deps import AiDep, GuardDep, SessionDep, SettingsDep, StoreDep, UserDep, project_or_404
from .problems import Problem
from .ratelimit import WriteLimit
from .schemas import (
    GitIn,
    ProjectGitOut,
    ProjectIn,
    ProjectOut,
    RawOut,
    SubmissionIn,
    SubmissionOut,
)

router = APIRouter(prefix="/api", dependencies=[GuardDep, WriteLimit])


class NoteIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=1, max_length=200_000)


@router.post("/projects", status_code=201, response_model=ProjectOut)
def create_project(body: ProjectIn, session: SessionDep, user: UserDep) -> tables.Project:
    project = tables.Project(name=body.name, local_only=body.local_only)
    session.add(project)
    session.flush()
    session.add(
        tables.AuditEvent(
            actor=user.code,
            action="project.create",
            subject_type="project",
            subject_id=str(project.id),
        )
    )
    return project


@router.put("/projects/{project_id}/git", response_model=ProjectGitOut)
def set_git(project_id: int, body: GitIn, session: SessionDep, user: UserDep) -> tables.Project:
    project = project_or_404(session, project_id)
    if body.git_host != "none" and not body.git_project:
        raise Problem(422, "cần git_project khi bật Git host")
    project.git_host = body.git_host
    project.git_project = body.git_project
    session.add(
        tables.AuditEvent(
            actor=user.code,
            action="project.git",
            subject_type="project",
            subject_id=str(project.id),
            detail={"git_host": body.git_host},
        )
    )
    return project


@router.get("/projects", response_model=list[ProjectOut])
def list_projects(session: SessionDep, user: UserDep) -> list[tables.Project]:
    return list(session.execute(select(tables.Project).order_by(tables.Project.id)).scalars())


@router.get("/projects/{project_id}", response_model=ProjectOut)
def read_project(project_id: int, session: SessionDep, user: UserDep) -> tables.Project:
    return project_or_404(session, project_id)


def _vision(request: Request, settings: Settings) -> LLMProvider | None:
    factory: ProviderFactory | None = request.app.state.providers
    if factory is None:
        return None
    try:
        return factory(Meter(budget_usd=settings.budget_usd_per_submission)).vision
    except LLMError:
        return None


def _ingest(
    request: Request,
    session: Session,
    store: RawStore,
    settings: Settings,
    project_id: int,
    name: str,
    data: bytes,
    user: str,
    kind: str | None = None,
) -> tables.RawItem:
    try:
        return ingest_raw(
            session,
            store,
            project_id=project_id,
            name=name,
            data=data,
            user=user,
            max_bytes=settings.max_upload_bytes,
            vision=_vision(request, settings),
            kind_override=kind,
        )
    except UploadRejected as exc:
        status = 413 if exc.code == "too_large" else 400
        raise Problem(status, str(exc), code=exc.code, file=name) from exc


@router.post("/projects/{project_id}/raws", status_code=201, response_model=list[RawOut])
def upload_raws(
    project_id: int,
    request: Request,
    session: SessionDep,
    store: StoreDep,
    settings: SettingsDep,
    user: UserDep,
    files: Annotated[list[UploadFile], File()],
) -> list[tables.RawItem]:
    project_or_404(session, project_id)
    if len(files) > settings.max_files_per_submission:
        raise Problem(413, f"tối đa {settings.max_files_per_submission} file mỗi lần")
    out = []
    for upload in files:
        data = upload.file.read(settings.max_upload_bytes + 1)
        name = upload.filename or ""
        out.append(_ingest(request, session, store, settings, project_id, name, data, user.code))
    return out


@router.post("/projects/{project_id}/notes", status_code=201, response_model=RawOut)
def paste_note(
    project_id: int,
    body: NoteIn,
    request: Request,
    session: SessionDep,
    store: StoreDep,
    settings: SettingsDep,
    user: UserDep,
) -> tables.RawItem:
    project_or_404(session, project_id)
    name = f"{body.title.strip().replace('/', '-')}.md"
    return _ingest(
        request, session, store, settings, project_id, name, body.text.encode(), user.code, "note"
    )


@router.get("/projects/{project_id}/raws", response_model=list[RawOut])
def list_raws(project_id: int, session: SessionDep, user: UserDep) -> list[tables.RawItem]:
    project_or_404(session, project_id)
    query = select(tables.RawItem).where(tables.RawItem.project_id == project_id)
    return list(session.execute(query.order_by(tables.RawItem.id.desc())).scalars())


@router.post(
    "/projects/{project_id}/submissions",
    status_code=201,
    response_model=SubmissionOut,
    dependencies=[AiDep],
)
def new_submission(
    project_id: int, body: SubmissionIn, session: SessionDep, user: UserDep
) -> tables.Submission:
    project_or_404(session, project_id)
    try:
        return create_submission(
            session, project_id=project_id, raw_ids=body.raw_ids, title=body.title, user=user.code
        )
    except SubmissionError as exc:
        raise Problem(400, str(exc)) from exc


@router.get("/projects/{project_id}/submissions", response_model=list[SubmissionOut])
def list_submissions(
    project_id: int, session: SessionDep, user: UserDep
) -> list[tables.Submission]:
    project_or_404(session, project_id)
    query = select(tables.Submission).where(tables.Submission.project_id == project_id)
    return list(session.execute(query.order_by(tables.Submission.id.desc())).scalars())
