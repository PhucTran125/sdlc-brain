from __future__ import annotations

import re
from datetime import date

from ...core.ids import NUMERIC_TYPES, SLUG_TYPES
from ...core.models import Feature, Item, Rule, TestCase
from ...core.render import item_path, parse_frontmatter, render_item
from ..config import GuardConfig
from ..context import KbContext, finding
from ..findings import Finding

REQUIRED_FRONTMATTER = {"id", "type", "status", "title", "source", "related"}
ID_PATTERN = re.compile(
    r"^(?:(?:RULE|FEAT|TC|Q)-\d{4}|(?:TERM|ACT|PROC|ENT)-[a-z0-9]+(?:-[a-z0-9]+)*)$"
)
TYPE_FIELDS = {"RULE": {"effective_from"}, "TC": {"covers", "kind"}, "Q": {"blocking", "blocks"}}


def s01_frontmatter(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    out = []
    for item in ctx.items:
        if not item.id:
            out.append(finding("S01", "mục chưa có id", item=item.key))
            continue
        data, _ = parse_frontmatter(render_item(item, ctx.segments))
        missing = (REQUIRED_FRONTMATTER | TYPE_FIELDS.get(item.type, set())) - data.keys()
        if missing:
            out.append(finding("S01", f"thiếu trường {sorted(missing)}", item=item.id))
    return out


def s02_ids(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    out = []
    seen: dict[str, int] = {}
    for item in ctx.items:
        ident = item.id or ""
        seen[ident] = seen.get(ident, 0) + 1
        if not ID_PATTERN.match(ident) or item.type not in NUMERIC_TYPES | dict.fromkeys(
            SLUG_TYPES
        ):
            out.append(finding("S02", f"id không đúng mẫu: {ident!r}", item=ident or item.key))
        if ident in ctx.existing_ids:
            out.append(finding("S02", f"id đã có trong kho: {ident}", item=ident))
    out.extend(finding("S02", f"id trùng: {i}", item=i) for i, n in seen.items() if n > 1)
    return out


def s03_status(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    return [
        finding("S03", f"status phải là draft, đang là {i.status}", item=i.id)
        for i in ctx.items
        if i.status != "draft"
    ]


def _refs(item: Item) -> list[str]:
    refs = [*item.related, *item.open_questions]
    if isinstance(item, Rule):
        refs += item.supersedes
    if isinstance(item, Feature):
        refs += [*item.actors, *item.rules, *(r for ac in item.acceptance for r in ac.rules)]
    if isinstance(item, TestCase):
        refs += item.covers
    refs += getattr(item, "blocks", [])
    return refs


def s04_references(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    known = ctx.known_ids()
    return [
        finding("S04", f"tham chiếu không tồn tại: {ref}", item=item.id)
        for item in ctx.items
        for ref in _refs(item)
        if ref not in known
    ]


def s06_paths(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    return [
        finding("S06", f"đường dẫn {item_path(i)} không khớp id", item=i.id)
        for i in ctx.items
        if i.id and not item_path(i).endswith(f"/{i.id}.md")
    ]


def _bad_date(value: str | None) -> bool:
    if value is None:
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return True
    return False


def s07_dates(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    out = []
    for rule in ctx.rules:
        for value in (rule.effective_from, rule.effective_to):
            if _bad_date(value):
                out.append(finding("S07", f"ngày không theo ISO 8601: {value}", item=rule.id))
        if not (_bad_date(rule.effective_from) or _bad_date(rule.effective_to)):
            start, end = rule.effective_from, rule.effective_to
            if start and end and start > end:
                out.append(finding("S07", "effective_from sau effective_to", item=rule.id))
    return out
