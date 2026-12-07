"""Tách văn bản md/txt thành các đoạn S-xxxx có vị trí, làm điểm neo cho trích dẫn."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel

from .text import normalize

SegmentKind = Literal["frontmatter", "heading", "paragraph", "list_item", "table_row"]

_HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
_LIST = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.*\S)\s*$")
_TABLE = re.compile(r"^\s*\|.*\|\s*$")
_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")


class Segment(BaseModel):
    id: str
    raw: str
    order: int
    kind: SegmentKind
    text: str
    line_start: int
    line_end: int
    heading_path: list[str] = []

    @property
    def loc(self) -> str:
        if self.line_start == self.line_end:
            return f"dòng {self.line_start}"
        return f"dòng {self.line_start}-{self.line_end}"


def _seg_id(n: int) -> str:
    return f"S-{n:04d}"


def segment_text(raw: str, text: str, *, start: int = 1) -> list[Segment]:
    """Tách `text` của file thô `raw` thành đoạn. `start` là số thứ tự id đầu tiên,
    để nhiều file trong một lô không trùng id."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out: list[Segment] = []
    headings: list[tuple[int, str]] = []
    counter = start

    def add(kind: SegmentKind, body: str, l0: int, l1: int) -> None:
        nonlocal counter
        body = normalize(body)
        if not body:
            return
        out.append(
            Segment(
                id=_seg_id(counter),
                raw=raw,
                order=len(out),
                kind=kind,
                text=body,
                line_start=l0,
                line_end=l1,
                heading_path=[h for _, h in headings],
            )
        )
        counter += 1

    i = 0
    n = len(lines)
    if n and lines[0].strip() == "---":
        j = 1
        while j < n and lines[j].strip() != "---":
            j += 1
        if j < n:
            add("frontmatter", " ".join(lines[1:j]), 1, j + 1)
            i = j + 1

    para: list[str] = []
    para_start = 0

    def flush() -> None:
        nonlocal para
        if para:
            add("paragraph", " ".join(para), para_start, para_start + len(para) - 1)
            para = []

    in_fence = False
    while i < n:
        line = lines[i]
        lineno = i + 1
        stripped = line.strip()
        if stripped.startswith("```"):
            flush()
            in_fence = not in_fence
            i += 1
            continue
        if in_fence:
            add("paragraph", line, lineno, lineno)
            i += 1
            continue
        if not stripped:
            flush()
            i += 1
            continue
        m = _HEADING.match(line)
        if m:
            flush()
            level = len(m.group(1))
            while headings and headings[-1][0] >= level:
                headings.pop()
            title = normalize(m.group(2))
            headings.append((level, title))
            add("heading", m.group(2), lineno, lineno)
            i += 1
            continue
        if _TABLE.match(line):
            flush()
            if not _TABLE_SEP.match(line):
                cells = [c.strip() for c in stripped.strip("|").split("|")]
                add("table_row", " | ".join(c for c in cells if c), lineno, lineno)
            i += 1
            continue
        m = _LIST.match(line)
        if m:
            flush()
            add("list_item", m.group(1), lineno, lineno)
            i += 1
            continue
        if not para:
            para_start = lineno
        para.append(stripped)
        i += 1
    flush()
    return out
