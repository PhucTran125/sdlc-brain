"""Nhận file thô: kiểm, lưu bất biến, tách đoạn với id S-xxxx ổn định theo dự án."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.segment import Segment
from ..db.models import AuditEvent, Project, RawItem, RawSegment
from ..ingest import NeedsVision, UnsupportedFile, read_bytes, source_rank, validate_upload
from ..ingest.pdf import NoTextLayer
from ..llm import LLMProvider
from ..store import RawStore


def _text_of(kind: str, data: bytes) -> str | None:
    return data.decode("utf-8", errors="ignore") if kind in ("md", "txt", "note") else None


def reassign_ids(segments: list[Segment], start: int) -> list[Segment]:
    return [s.model_copy(update={"id": f"S-{start + n:04d}"}) for n, s in enumerate(segments)]


def _reserve_ids(session: Session, project_id: int, count: int) -> int:
    project = session.execute(
        select(Project).where(Project.id == project_id).with_for_update()
    ).scalar_one()
    first = project.next_segment
    project.next_segment = first + count
    return first


def _save_segments(session: Session, raw: RawItem, segments: list[Segment]) -> None:
    first = _reserve_ids(session, raw.project_id, len(segments))
    for seg in reassign_ids(segments, first):
        session.add(
            RawSegment(
                id=seg.id,
                project_id=raw.project_id,
                raw_id=raw.id,
                ordinal=seg.order,
                kind=seg.kind,
                text=seg.text,
                line_start=seg.line_start,
                line_end=seg.line_end,
                heading_path=seg.heading_path,
            )
        )


def ingest_raw(
    session: Session,
    store: RawStore,
    *,
    project_id: int,
    name: str,
    data: bytes,
    user: str,
    max_bytes: int,
    vision: LLMProvider | None = None,
    kind_override: str | None = None,
) -> RawItem:
    valid = validate_upload(name, data, max_bytes)
    existing = session.execute(
        select(RawItem).where(RawItem.project_id == project_id, RawItem.sha256 == valid.sha256)
    ).scalar_one_or_none()
    if existing is not None:
        return existing
    kind = kind_override or valid.kind
    raw = RawItem(
        project_id=project_id,
        kind=kind,
        filename=valid.name,
        sha256=valid.sha256,
        storage_uri=store.put(valid.sha256, data),
        size=valid.size,
        source_rank=source_rank(valid.name, kind, _text_of(kind, data)),
        uploaded_by=user,
    )
    session.add(raw)
    session.flush()
    try:
        segments = read_bytes(kind, valid.name, data, vision=vision)
        _save_segments(session, raw, segments)
        raw.parse_status = "ok"
    except (NeedsVision, NoTextLayer, UnsupportedFile) as exc:
        raw.parse_status = "failed"
        raw.parse_error = str(exc)
    session.add(
        AuditEvent(
            actor=user,
            action="raw.upload",
            subject_type="raw_item",
            subject_id=str(raw.id),
            detail={"sha256": valid.sha256, "kind": kind, "status": raw.parse_status},
        )
    )
    session.flush()
    return raw


def load_segments(session: Session, raw_ids: list[int]) -> tuple[list[Segment], dict[str, int]]:
    rows = session.execute(
        select(RawSegment, RawItem)
        .join(RawItem, RawItem.id == RawSegment.raw_id)
        .where(RawSegment.raw_id.in_(raw_ids))
        .order_by(RawSegment.raw_id, RawSegment.ordinal)
    ).all()
    segments = [
        Segment(
            id=seg.id,
            raw=raw.filename,
            order=seg.ordinal,
            kind=seg.kind,
            text=seg.text,
            line_start=seg.line_start,
            line_end=seg.line_end,
            heading_path=seg.heading_path,
            where=f"trang {seg.line_start}" if raw.kind == "pdf" else None,
        )
        for seg, raw in rows
    ]
    ranks = {raw.filename: raw.source_rank for _, raw in rows}
    return segments, ranks
