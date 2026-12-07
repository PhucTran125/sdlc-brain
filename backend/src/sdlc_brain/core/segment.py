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
    where: str | None = None

    @property
    def loc(self) -> str:
        if self.where:
            return self.where
        if self.line_start == self.line_end:
            return f"dòng {self.line_start}"
        return f"dòng {self.line_start}-{self.line_end}"


class _Splitter:
    def __init__(self, raw: str, lines: list[str], start: int) -> None:
        self.raw = raw
        self.lines = lines
        self.out: list[Segment] = []
        self.headings: list[tuple[int, str]] = []
        self.counter = start
        self.para: list[str] = []
        self.para_start = 0
        self.in_fence = False

    def add(self, kind: SegmentKind, body: str, first: int, last: int) -> None:
        text = normalize(body)
        if not text:
            return
        self.out.append(
            Segment(
                id=f"S-{self.counter:04d}",
                raw=self.raw,
                order=len(self.out),
                kind=kind,
                text=text,
                line_start=first,
                line_end=last,
                heading_path=[h for _, h in self.headings],
            )
        )
        self.counter += 1

    def flush(self) -> None:
        if self.para:
            last = self.para_start + len(self.para) - 1
            self.add("paragraph", " ".join(self.para), self.para_start, last)
            self.para = []

    def frontmatter(self) -> int:
        if not self.lines or self.lines[0].strip() != "---":
            return 0
        end = next((i for i in range(1, len(self.lines)) if self.lines[i].strip() == "---"), None)
        if end is None:
            return 0
        self.add("frontmatter", " ".join(self.lines[1:end]), 1, end + 1)
        return end + 1

    def heading(self, match: re.Match[str], number: int) -> None:
        self.flush()
        level = len(match.group(1))
        while self.headings and self.headings[-1][0] >= level:
            self.headings.pop()
        self.headings.append((level, normalize(match.group(2))))
        self.add("heading", match.group(2), number, number)

    def table_row(self, line: str, number: int) -> None:
        self.flush()
        if _TABLE_SEP.match(line):
            return
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        self.add("table_row", " | ".join(c for c in cells if c), number, number)

    def line(self, line: str, number: int) -> None:
        stripped = line.strip()
        if stripped.startswith("```"):
            self.flush()
            self.in_fence = not self.in_fence
            return
        if self.in_fence:
            self.add("paragraph", line, number, number)
            return
        if not stripped:
            self.flush()
            return
        heading = _HEADING.match(line)
        if heading:
            self.heading(heading, number)
            return
        if _TABLE.match(line):
            self.table_row(line, number)
            return
        item = _LIST.match(line)
        if item:
            self.flush()
            self.add("list_item", item.group(1), number, number)
            return
        if not self.para:
            self.para_start = number
        self.para.append(stripped)


def segment_text(raw: str, text: str, *, start: int = 1) -> list[Segment]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    splitter = _Splitter(raw, lines, start)
    first = splitter.frontmatter()
    for index in range(first, len(lines)):
        splitter.line(lines[index], index + 1)
    splitter.flush()
    return splitter.out
