"""Dự án, file thô và bài nộp."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import models as tables
from ..ingest import UploadRejected
from ..llm import LLMError, LLMProvider, Meter
from ..services import audit, git_access
from ..services.access import Permission, roles_in
from ..services.ingest import ingest_raw
from ..services.providers import ProviderFactory
from ..services.submissions import SubmissionError, create_submission
from ..settings import Settings
from ..store import RawStore
from .access import in_project, permissions_for, require_git_token
from .deps import (
    AdminDep,
    GuardDep,
    SessionDep,
    SettingsDep,
    StoreDep,
    UserDep,
    require_ai,
)
from .problems import Problem
from .ratelimit import WriteLimit
from .schemas import (
    GitIn,
    ProjectIn,
    ProjectNameIn,
    ProjectOut,
    RawOut,
    SubmissionIn,
    SubmissionOut,
)

router = APIRouter(prefix="/api", dependencies=[GuardDep, WriteLimit])


class NoteIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=1, max_length=200_000)


CanView = Annotated[tables.Project, Depends(in_project(Permission.VIEW))]
CanPropose = Annotated[tables.Project, Depends(in_project(Permission.PROPOSE))]
CanConfigure = Annotated[tables.Project, Depends(in_project(Permission.CONFIGURE))]


def _project_out(
    request: Request, session: Session, user: tables.Account, project: tables.Project
) -> ProjectOut:
    held = permissions_for(request, session, user, project.id)
    return ProjectOut(
        id=project.id,
        name=project.name,
        local_only=project.local_only,
        git_server_id=project.git_server_id,
        git_server_name=project.git_server.name if project.git_server else None,
        git_project=project.git_project,
        git_base_branch=project.git_base_branch,
        created_at=project.created_at,
        permissions=sorted(held),
        roles=roles_in(session, user, project.id),
    )


@router.post("/projects", status_code=201, response_model=ProjectOut)
def create_project(
    body: ProjectIn, request: Request, session: SessionDep, user: AdminDep
) -> ProjectOut:
    project = tables.Project(name=body.name, local_only=body.local_only)
    session.add(project)
    session.flush()
    audit.record(session, user, "project.create", "project", project.id)
    return _project_out(request, session, user, project)


@router.put("/projects/{project_id}", response_model=ProjectOut)
def rename_project(
    body: ProjectNameIn, request: Request, project: CanConfigure, session: SessionDep, user: UserDep
) -> ProjectOut:
    audit.record(
        session, user, "project.rename", "project", project.id, before=project.name, after=body.name
    )
    project.name = body.name
    return _project_out(request, session, user, project)


@router.put("/projects/{project_id}/git", response_model=ProjectOut)
def set_git(
    body: GitIn, request: Request, project: CanConfigure, session: SessionDep, user: UserDep
) -> ProjectOut:
    try:
        git_access.set_project_repo(
            session, project, body.git_server_id, body.git_project, body.git_base_branch
        )
    except git_access.GitConflict as exc:
        raise Problem(409, str(exc)) from exc
    except git_access.GitSetupError as exc:
        raise Problem(422, str(exc)) from exc
    session.refresh(project)
    audit.record(
        session,
        user,
        "project.git",
        "project",
        project.id,
        server_id=project.git_server_id,
        repo=project.git_project,
        branch=project.git_base_branch,
    )
    return _project_out(request, session, user, project)


@router.get("/projects", response_model=list[ProjectOut])
def list_projects(request: Request, session: SessionDep, user: UserDep) -> list[ProjectOut]:
    rows = session.scalars(select(tables.Project).order_by(tables.Project.id))
    shown = [_project_out(request, session, user, project) for project in rows]
    return [project for project in shown if Permission.VIEW in project.permissions]


@router.get("/projects/{project_id}", response_model=ProjectOut)
def read_project(
    request: Request, project: CanView, session: SessionDep, user: UserDep
) -> ProjectOut:
    return _project_out(request, session, user, project)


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
    user: tables.Account,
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
    project: CanPropose,
    request: Request,
    session: SessionDep,
    store: StoreDep,
    settings: SettingsDep,
    user: UserDep,
    files: Annotated[list[UploadFile], File()],
) -> list[tables.RawItem]:
    if len(files) > settings.max_files_per_submission:
        raise Problem(413, f"tối đa {settings.max_files_per_submission} file mỗi lần")
    out = []
    for upload in files:
        data = upload.file.read(settings.max_upload_bytes + 1)
        name = upload.filename or ""
        out.append(_ingest(request, session, store, settings, project.id, name, data, user))
    return out


@router.post("/projects/{project_id}/notes", status_code=201, response_model=RawOut)
def paste_note(
    project: CanPropose,
    body: NoteIn,
    request: Request,
    session: SessionDep,
    store: StoreDep,
    settings: SettingsDep,
    user: UserDep,
) -> tables.RawItem:
    name = f"{body.title.strip().replace('/', '-')}.md"
    return _ingest(
        request, session, store, settings, project.id, name, body.text.encode(), user, "note"
    )


@router.get("/projects/{project_id}/raws", response_model=list[RawOut])
def list_raws(project: CanView, session: SessionDep) -> list[tables.RawItem]:
    query = select(tables.RawItem).where(tables.RawItem.project_id == project.id)
    return list(session.execute(query.order_by(tables.RawItem.id.desc())).scalars())


@router.post("/projects/{project_id}/submissions", status_code=201, response_model=SubmissionOut)
def new_submission(
    project: CanPropose, body: SubmissionIn, request: Request, session: SessionDep, user: UserDep
) -> tables.Submission:
    require_ai(request)
    require_git_token(session, project, user)
    try:
        return create_submission(
            session, project_id=project.id, raw_ids=body.raw_ids, title=body.title, user=user
        )
    except SubmissionError as exc:
        raise Problem(400, str(exc)) from exc


@router.get("/projects/{project_id}/submissions", response_model=list[SubmissionOut])
def list_submissions(project: CanView, session: SessionDep) -> list[tables.Submission]:
    query = select(tables.Submission).where(tables.Submission.project_id == project.id)
    return list(session.execute(query.order_by(tables.Submission.id.desc())).scalars())
