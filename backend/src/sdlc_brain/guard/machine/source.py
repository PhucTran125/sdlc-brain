from __future__ import annotations

import re

from ...core.models import Item
from ..config import GuardConfig
from ..context import KbContext, finding
from ..findings import Finding

_NUMBER = re.compile(r"\d[\d.,]*\d|\d")
_MARKS = {"R": re.compile(r"\[R\]"), "!": re.compile(r"\[!\]"), "?": re.compile(r"\[\?\]")}


def numbers(text: str) -> set[str]:
    return {re.sub(r"[.,]", "", m) for m in _NUMBER.findall(text)}


def t01_has_source(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    out = []
    for item in ctx.items:
        if item.type == "TC":
            continue
        claims = item.claims()
        if not claims:
            out.append(finding("T01", "mục không có nguồn nào", item=item.id))
        out.extend(
            finding("T01", f"đoạn nguồn không tồn tại: {c.segment_id}", item=item.id)
            for c in claims
            if c.segment_id not in ctx.segments
        )
    return out


def t02_quotes(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    out = []
    for item in ctx.items:
        for claim in item.claims():
            if claim.match in ("none", "too_short", None):
                out.append(
                    finding(
                        "T02",
                        "quote không xác minh được trong đoạn nguồn",
                        item=item.id,
                        quote=claim.quote,
                        segment_id=claim.segment_id,
                    )
                )
    return out


def t04_numbers(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    out = []
    for item in ctx.items:
        for claim in item.claims():
            segment = ctx.segments.get(claim.segment_id)
            if segment is None:
                continue
            missing = numbers(claim.text) - numbers(segment.text) - numbers(claim.quote)
            if missing:
                out.append(
                    finding(
                        "T04",
                        f"con số không có trong nguồn: {sorted(missing)}",
                        item=item.id,
                        quote=claim.quote,
                        segment_id=claim.segment_id,
                    )
                )
    return out


def _cited(items: list[Item]) -> set[str]:
    return {c.segment_id for i in items for c in i.claims()}


def t06_coverage(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    cited = _cited(ctx.items)
    return [
        finding(
            "T06",
            "dòng yêu cầu trong nguồn chưa được ánh xạ tới mục nào",
            segment_id=seg.id,
            quote=seg.text[:200],
        )
        for seg in ctx.segments.values()
        if (_MARKS["R"].search(seg.text) or _MARKS["!"].search(seg.text)) and seg.id not in cited
    ]


def t07_open_questions(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    asked = {q.question.segment_id for q in ctx.questions}
    return [
        finding(
            "T07",
            "dòng [?] trong nguồn chưa có câu hỏi Q",
            segment_id=seg.id,
            quote=seg.text[:200],
        )
        for seg in ctx.segments.values()
        if _MARKS["?"].search(seg.text) and seg.id not in asked
    ]
