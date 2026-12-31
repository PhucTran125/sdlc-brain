"""Mô hình dữ liệu của API (sinh OpenAPI 3.1)."""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from ..services.access import Permission, Role


class FieldError(BaseModel):
    field: str
    message: str


class ProblemDetails(BaseModel):
    type: str
    title: str
    status: int
    detail: str
    instance: str
    code: str | None = None
    errors: list[FieldError] | None = None


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ProjectNameIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class ProjectIn(ProjectNameIn):
    local_only: bool = False


class ProjectOut(Out):
    id: int
    name: str
    local_only: bool
    git_server_id: int | None
    git_server_name: str | None
    git_project: str | None
    git_base_branch: str
    created_at: dt.datetime
    permissions: list[Permission]
    roles: list[Role]


class GitIn(BaseModel):
    git_server_id: int | None
    git_project: str | None = Field(default=None, max_length=300)
    git_base_branch: str = Field(default="main", max_length=200)


class RawOut(Out):
    id: int
    filename: str
    kind: str
    size: int
    source_rank: int
    parse_status: str
    parse_error: str | None
    created_at: dt.datetime


class SubmissionIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    raw_ids: list[int] = Field(min_length=1)


class SubmissionOut(Out):
    id: int
    project_id: int
    title: str
    status: str
    round: int
    verdict: str | None
    mr_url: str | None
    mr_error: str | None
    merged_by_name: str | None
    merged_at: dt.datetime | None
    tokens_in: int
    tokens_out: int
    cost_usd: float
    error: str | None
    created_by: str
    created_by_name: str
    created_at: dt.datetime
    updated_at: dt.datetime | None


class FindingOut(Out):
    id: int
    round: int
    criterion: str
    severity: str
    method: str
    fix_by: str
    item: str | None
    message: str
    quote: str | None
    segment_id: str | None
    suggested_fix: str | None
    demoted: bool


class QuestionOut(Out):
    id: int
    kb_id: str
    text: str
    segment_id: str | None
    quote: str | None
    blocking: bool
    asked_to: str | None
    state: str
    answer_text: str | None


class AnswersIn(BaseModel):
    answers: dict[str, str] = Field(min_length=1)


class SegmentOut(Out):
    id: str
    kind: str
    text: str
    line_start: int
    line_end: int
    heading_path: list[str]


class RawWithSegments(BaseModel):
    raw: RawOut
    segments: list[SegmentOut]


class SourceOut(BaseModel):
    segment_id: str
    quote: str
    match: str
    score: float


class DraftOut(BaseModel):
    kb_id: str
    type: str
    title: str
    path: str
    body_md: str
    frontmatter: dict[str, Any]
    sources: list[SourceOut]


class CompareOut(BaseModel):
    round: int
    raws: list[RawWithSegments]
    items: list[DraftOut]
    findings: list[FindingOut]
