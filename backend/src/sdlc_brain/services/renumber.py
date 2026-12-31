"""Cấp lại mã cho các mục trùng mã với mục đã có trong kho.

Mã được cấp lúc chuẩn hóa, nên hai lô làm song song có thể cùng nhận RULE-0001. Lô vào sau phải
đổi mã, nếu không file của nó đè lên tri thức đã duyệt.
"""

from __future__ import annotations

import re

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..core.ids import IdAllocator
from ..core.models import Feature, Item
from ..core.render import render_item
from ..core.segment import Segment
from ..db import models as tables
from .persist import load_items, save_item


def _new_ids(items: list[Item], taken: set[str]) -> dict[str, str]:
    allocator = IdAllocator(taken | {i.id for i in items if i.id})
    changed: dict[str, str] = {}
    for item in items:
        if item.id not in taken or item.id is None:
            continue
        fresh = allocator.allocate(item.type, item.title)
        changed[item.id] = item.id = item.key = fresh
        for n, ac in enumerate(item.acceptance if isinstance(item, Feature) else [], start=1):
            if ac.id is not None:
                changed[ac.id] = ac.id = allocator.ac_id(fresh, n)
    return changed


def _replace_rows(
    session: Session, sub: tables.Submission, items: list[Item], by_id: dict[str, Segment]
) -> None:
    here = (
        tables.DraftItem.submission_id == sub.id,
        tables.DraftItem.round == sub.round,
    )
    old = select(tables.DraftItem.id).where(*here)
    session.execute(delete(tables.SourceRef).where(tables.SourceRef.draft_item_id.in_(old)))
    session.execute(delete(tables.DraftItem).where(*here))
    for item in items:
        save_item(session, sub.id, sub.round, item, render_item(item, by_id))


def _rename_mentions(session: Session, sub: tables.Submission, changed: dict[str, str]) -> None:
    pattern = re.compile(
        "|".join(rf"\b{re.escape(old)}\b(?!-)" for old in sorted(changed, key=len, reverse=True))
    )

    def swap(text: str | None) -> str | None:
        return pattern.sub(lambda m: changed[m[0]], text) if text else text

    for finding in session.scalars(
        select(tables.Finding).where(
            tables.Finding.submission_id == sub.id, tables.Finding.round == sub.round
        )
    ):
        finding.item, finding.feature = swap(finding.item), swap(finding.feature)
        finding.message = swap(finding.message) or ""
        finding.suggested_fix = swap(finding.suggested_fix)
    for question in session.scalars(
        select(tables.Question).where(tables.Question.submission_id == sub.id)
    ):
        question.kb_id = changed.get(question.kb_id, question.kb_id)


def renumber(
    session: Session, sub: tables.Submission, taken: set[str], by_id: dict[str, Segment]
) -> dict[str, str]:
    items = load_items(session, sub.id, sub.round)
    changed = _new_ids(items, taken)
    if not changed:
        return {}
    for item in items:
        item.remap(lambda refs: [changed.get(ref, ref) for ref in refs])
    _replace_rows(session, sub, items, by_id)
    _rename_mentions(session, sub, changed)
    session.flush()
    return changed
