from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

Json = JSON().with_variant(JSONB(), "postgresql")


class Base(DeclarativeBase):
    pass


def account_column() -> Mapped[int | None]:
    return mapped_column(ForeignKey("account.id"), nullable=True)


def now_column() -> Mapped[dt.datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class Account(Base):
    __tablename__ = "account"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(50))
    code_key: Mapped[str] = mapped_column(String(150), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    search_key: Mapped[str] = mapped_column(String(800))
    password_hash: Mapped[str | None] = mapped_column(String(300), nullable=True)
    temp_password_until: Mapped[dt.datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_login_at: Mapped[dt.datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[dt.datetime] = now_column()


class AuthSession(Base):
    __tablename__ = "auth_session"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("account.id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[dt.datetime] = now_column()
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))


class GitServer(Base):
    __tablename__ = "git_server"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(100))
    base_url: Mapped[str] = mapped_column(String(300), unique=True)


class GitToken(Base):
    __tablename__ = "git_token"
    account_id: Mapped[int] = mapped_column(
        ForeignKey("account.id", ondelete="CASCADE"), primary_key=True
    )
    server_id: Mapped[int] = mapped_column(
        ForeignKey("git_server.id", ondelete="CASCADE"), primary_key=True
    )
    token_sealed: Mapped[str] = mapped_column(Text)
    hint: Mapped[str] = mapped_column(String(20))
    username: Mapped[str] = mapped_column(String(200))
    expires_at: Mapped[dt.date | None] = mapped_column(Date, nullable=True)
    updated_at: Mapped[dt.datetime] = now_column()


class Project(Base):
    __tablename__ = "project"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    git_server_id: Mapped[int | None] = mapped_column(ForeignKey("git_server.id"), nullable=True)
    git_project: Mapped[str | None] = mapped_column(String(300), nullable=True)
    git_base_branch: Mapped[str] = mapped_column(String(200), default="main")
    kb_path: Mapped[str] = mapped_column(String(200), default="kb")
    template_version: Mapped[str] = mapped_column(String(40), default="t1")
    checklist_version: Mapped[str] = mapped_column(String(40), default="gate0-v1")
    local_only: Mapped[bool] = mapped_column(Boolean, default=False)
    next_segment: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[dt.datetime] = now_column()
    git_server: Mapped[GitServer | None] = relationship(lazy="selectin")


class ProjectMember(Base):
    __tablename__ = "project_member"
    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), primary_key=True
    )
    account_id: Mapped[int] = mapped_column(
        ForeignKey("account.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    role: Mapped[str] = mapped_column(String(20), primary_key=True)
    added_by_id: Mapped[int | None] = account_column()
    created_at: Mapped[dt.datetime] = now_column()


class RawItem(Base):
    __tablename__ = "raw_item"
    __table_args__ = (UniqueConstraint("project_id", "sha256"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("project.id"))
    kind: Mapped[str] = mapped_column(String(20))
    filename: Mapped[str] = mapped_column(String(300))
    sha256: Mapped[str] = mapped_column(String(64))
    storage_uri: Mapped[str] = mapped_column(String(500))
    size: Mapped[int] = mapped_column(BigInteger)
    source_rank: Mapped[int] = mapped_column(Integer, default=3)
    uploaded_by: Mapped[str] = mapped_column(String(200))
    uploaded_by_id: Mapped[int | None] = account_column()
    parse_status: Mapped[str] = mapped_column(String(20), default="pending")
    parse_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[dt.datetime] = now_column()


class RawSegment(Base):
    __tablename__ = "raw_segment"
    project_id: Mapped[int] = mapped_column(ForeignKey("project.id"), primary_key=True)
    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    raw_id: Mapped[int] = mapped_column(ForeignKey("raw_item.id"), index=True)
    ordinal: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(20))
    text: Mapped[str] = mapped_column(Text)
    line_start: Mapped[int] = mapped_column(Integer)
    line_end: Mapped[int] = mapped_column(Integer)
    heading_path: Mapped[list[str]] = mapped_column(Json, default=list)


class Submission(Base):
    __tablename__ = "submission"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("project.id"))
    title: Mapped[str] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(20), default="received", index=True)
    round: Mapped[int] = mapped_column(Integer, default=0)
    verdict: Mapped[str | None] = mapped_column(String(30), nullable=True)
    branch: Mapped[str | None] = mapped_column(String(200), nullable=True)
    mr_iid: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mr_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    mr_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mr_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    merged_by_id: Mapped[int | None] = account_column()
    merged_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[str] = mapped_column(String(200))
    created_by_id: Mapped[int | None] = account_column()
    tokens_in: Mapped[int] = mapped_column(BigInteger, default=0)
    tokens_out: Mapped[int] = mapped_column(BigInteger, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[dt.datetime] = now_column()
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    creator: Mapped[Account | None] = relationship(
        foreign_keys="Submission.created_by_id", lazy="selectin"
    )
    merger: Mapped[Account | None] = relationship(
        foreign_keys="Submission.merged_by_id", lazy="selectin"
    )

    @property
    def created_by_name(self) -> str:
        return self.creator.name if self.creator else self.created_by

    @property
    def merged_by_name(self) -> str | None:
        return self.merger.name if self.merger else None


class SubmissionRaw(Base):
    __tablename__ = "submission_raw"
    submission_id: Mapped[int] = mapped_column(ForeignKey("submission.id"), primary_key=True)
    raw_id: Mapped[int] = mapped_column(ForeignKey("raw_item.id"), primary_key=True)


class Run(Base):
    __tablename__ = "run"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submission.id"), index=True)
    round: Mapped[int] = mapped_column(Integer)
    role: Mapped[str] = mapped_column(String(30))
    profile: Mapped[str] = mapped_column(String(100))
    model: Mapped[str] = mapped_column(String(100))
    prompt_version: Mapped[str] = mapped_column(String(40))
    input_hash: Mapped[str] = mapped_column(String(64))
    tokens_in: Mapped[int] = mapped_column(BigInteger, default=0)
    tokens_out: Mapped[int] = mapped_column(BigInteger, default=0)
    cache_read: Mapped[int] = mapped_column(BigInteger, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="ok")
    created_at: Mapped[dt.datetime] = now_column()


class DraftItem(Base):
    __tablename__ = "draft_item"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submission.id"), index=True)
    round: Mapped[int] = mapped_column(Integer)
    type: Mapped[str] = mapped_column(String(10))
    kb_id: Mapped[str] = mapped_column(String(100))
    path: Mapped[str] = mapped_column(String(300))
    title: Mapped[str] = mapped_column(String(500))
    frontmatter: Mapped[dict[str, Any]] = mapped_column(Json)
    body_md: Mapped[str] = mapped_column(Text)
    model_json: Mapped[dict[str, Any]] = mapped_column(Json)
    content_sha: Mapped[str] = mapped_column(String(64))


class SourceRef(Base):
    __tablename__ = "source_ref"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    draft_item_id: Mapped[int] = mapped_column(ForeignKey("draft_item.id"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    segment_id: Mapped[str] = mapped_column(String(20))
    quote: Mapped[str] = mapped_column(Text)
    match: Mapped[str] = mapped_column(String(10))
    score: Mapped[float] = mapped_column(Float, default=0.0)


class Finding(Base):
    __tablename__ = "finding"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submission.id"), index=True)
    round: Mapped[int] = mapped_column(Integer)
    criterion: Mapped[str] = mapped_column(String(10))
    severity: Mapped[str] = mapped_column(String(10))
    method: Mapped[str] = mapped_column(String(10))
    fix_by: Mapped[str] = mapped_column(String(10))
    item: Mapped[str | None] = mapped_column(String(100), nullable=True)
    feature: Mapped[str | None] = mapped_column(String(100), nullable=True)
    message: Mapped[str] = mapped_column(Text)
    quote: Mapped[str | None] = mapped_column(Text, nullable=True)
    segment_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    suggested_fix: Mapped[str | None] = mapped_column(Text, nullable=True)
    demoted: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(10), default="open")
    dismiss_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence: Mapped[dict[str, Any]] = mapped_column(Json, default=dict)


class Question(Base):
    __tablename__ = "question"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submission.id"), index=True)
    kb_id: Mapped[str] = mapped_column(String(20))
    text: Mapped[str] = mapped_column(Text)
    segment_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    quote: Mapped[str | None] = mapped_column(Text, nullable=True)
    blocking: Mapped[bool] = mapped_column(Boolean, default=False)
    asked_to: Mapped[str | None] = mapped_column(String(200), nullable=True)
    state: Mapped[str] = mapped_column(String(10), default="open")
    answer_raw_id: Mapped[int | None] = mapped_column(ForeignKey("raw_item.id"), nullable=True)
    answer_text: Mapped[str | None] = mapped_column(Text, nullable=True)


class Job(Base):
    __tablename__ = "job"
    __table_args__ = (Index("ix_job_pick", "status", "run_after"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(30))
    payload: Mapped[dict[str, Any]] = mapped_column(Json, default=dict)
    status: Mapped[str] = mapped_column(String(10), default="queued")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3)
    run_after: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    locked_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    locked_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[dt.datetime] = now_column()


class AuditEvent(Base):
    __tablename__ = "audit_event"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor: Mapped[str] = mapped_column(String(200))
    actor_id: Mapped[int | None] = account_column()
    action: Mapped[str] = mapped_column(String(50))
    subject_type: Mapped[str] = mapped_column(String(30))
    subject_id: Mapped[str] = mapped_column(String(50))
    detail: Mapped[dict[str, Any]] = mapped_column(Json, default=dict)
    at: Mapped[dt.datetime] = now_column()


class LlmQualification(Base):
    __tablename__ = "llm_qualification"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    profile: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(30))
    prompt_version: Mapped[str] = mapped_column(String(40))
    checklist_version: Mapped[str] = mapped_column(String(40))
    results: Mapped[dict[str, Any]] = mapped_column(Json)
    state: Mapped[str] = mapped_column(String(10), default="shadow")
    at: Mapped[dt.datetime] = now_column()
