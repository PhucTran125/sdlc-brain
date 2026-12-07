"""Ghi kết quả một vòng vào DB: mục nháp, nguồn trích, phát hiện, câu hỏi, lượt chạy."""

from __future__ import annotations

import hashlib

from pydantic import TypeAdapter
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.models import Item, Question
from ..core.render import item_path, parse_frontmatter, render_item
from ..core.segment import Segment
from ..db import models as db
from ..guard.findings import Finding
from ..llm import Usage
from ..llm.budget import cost_of
from ..llm.profile import Profile
from ..pipeline import RunResult

ITEMS = TypeAdapter(Item)


def _save_item(session: Session, sub_id: int, round_no: int, item: Item, text: str) -> None:
    data, body = parse_frontmatter(text)
    row = db.DraftItem(
        submission_id=sub_id,
        round=round_no,
        type=item.type,
        kb_id=item.id or item.key,
        path=item_path(item),
        title=item.title,
        frontmatter=data,
        body_md=body,
        model_json=item.model_dump(mode="json"),
        content_sha=hashlib.sha256(text.encode()).hexdigest(),
    )
    session.add(row)
    session.flush()
    for position, claim in enumerate(item.claims()):
        session.add(
            db.SourceRef(
                draft_item_id=row.id,
                position=position,
                segment_id=claim.segment_id,
                quote=claim.quote,
                match=claim.match or "none",
                score=claim.score or 0.0,
            )
        )


def _save_finding(session: Session, sub_id: int, round_no: int, f: Finding) -> None:
    session.add(
        db.Finding(
            submission_id=sub_id,
            round=round_no,
            criterion=f.criterion,
            severity=f.severity,
            method=f.method,
            fix_by=f.fix_by,
            item=f.item,
            feature=f.feature,
            message=f.message,
            quote=f.quote,
            segment_id=f.segment_id,
            suggested_fix=f.suggested_fix,
            demoted=f.demoted,
            evidence=f.evidence,
        )
    )


def _sync_questions(session: Session, sub_id: int, items: list[Item]) -> None:
    known = {
        q.kb_id: q
        for q in session.execute(
            select(db.Question).where(db.Question.submission_id == sub_id)
        ).scalars()
    }
    for item in items:
        if not isinstance(item, Question) or item.id is None:
            continue
        row = known.get(item.id)
        if row is None:
            row = db.Question(submission_id=sub_id, kb_id=item.id, text=item.question.text)
            session.add(row)
        row.text = item.question.text
        row.segment_id = item.question.segment_id
        row.quote = item.question.quote
        row.blocking = item.blocking
        row.asked_to = item.asked_to
        if row.state == "open" and item.state != "open":
            row.state = item.state


def _save_run(
    session: Session,
    sub_id: int,
    round_no: int,
    role: str,
    profile: Profile,
    usage: Usage,
    prompt_version: str,
    input_hash: str,
) -> float:
    cost = cost_of(usage, profile.pricing)
    session.add(
        db.Run(
            submission_id=sub_id,
            round=round_no,
            role=role,
            profile=profile.name,
            model=profile.model,
            prompt_version=prompt_version,
            input_hash=input_hash,
            tokens_in=usage.input_tokens,
            tokens_out=usage.output_tokens,
            cache_read=usage.cache_read_tokens,
            cost_usd=cost,
        )
    )
    return cost


def input_hash(segments: list[Segment]) -> str:
    digest = hashlib.sha256()
    for seg in segments:
        digest.update(f"{seg.id}\0{seg.text}\0".encode())
    return digest.hexdigest()


def persist_round(
    session: Session,
    sub: db.Submission,
    result: RunResult,
    segments: list[Segment],
    extractor: Profile,
    guard: Profile | None,
    versions: tuple[str, str],
) -> None:
    by_id = {s.id: s for s in segments}
    for item in result.items:
        if item.id:
            _save_item(session, sub.id, result.round_no, item, render_item(item, by_id))
    for finding in result.findings:
        _save_finding(session, sub.id, result.round_no, finding)
    _sync_questions(session, sub.id, result.items)
    digest = input_hash(segments)
    cost = _save_run(
        session,
        sub.id,
        result.round_no,
        "extractor",
        extractor,
        result.outcome.usage,
        versions[0],
        digest,
    )
    usage = result.outcome.usage
    if guard is not None:
        cost += _save_run(
            session,
            sub.id,
            result.round_no,
            "guard_llm",
            guard,
            result.guard_usage,
            versions[1],
            digest,
        )
        usage = usage + result.guard_usage
    sub.round = result.round_no
    sub.verdict = result.verdict
    sub.tokens_in += usage.input_tokens
    sub.tokens_out += usage.output_tokens
    sub.cost_usd += cost


def load_items(session: Session, sub_id: int, round_no: int) -> list[Item]:
    rows = session.execute(
        select(db.DraftItem)
        .where(db.DraftItem.submission_id == sub_id, db.DraftItem.round == round_no)
        .order_by(db.DraftItem.id)
    ).scalars()
    return [ITEMS.validate_python(r.model_json) for r in rows]


def load_findings(session: Session, sub_id: int, round_no: int) -> list[Finding]:
    rows = session.execute(
        select(db.Finding).where(db.Finding.submission_id == sub_id, db.Finding.round == round_no)
    ).scalars()
    return [
        Finding(
            criterion=r.criterion,
            severity=r.severity,
            method=r.method,
            item=r.item,
            feature=r.feature,
            message=r.message,
            quote=r.quote,
            segment_id=r.segment_id,
            suggested_fix=r.suggested_fix,
            fix_by=r.fix_by,
            demoted=r.demoted,
            evidence=r.evidence,
        )
        for r in rows
    ]
