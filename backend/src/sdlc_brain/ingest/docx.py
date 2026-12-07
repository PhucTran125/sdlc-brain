from __future__ import annotations

import io

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

HEADING_PREFIXES = ("heading", "tiêu đề", "title")


def _heading_level(style: str) -> int:
    lowered = style.casefold()
    if not lowered.startswith(HEADING_PREFIXES):
        return 0
    digits = "".join(ch for ch in lowered if ch.isdigit())
    return int(digits) if digits else 1


def _paragraph(p: Paragraph) -> str:
    text = p.text.strip()
    if not text:
        return ""
    style = p.style.name if p.style is not None and p.style.name else ""
    level = _heading_level(style)
    if level:
        return f"{'#' * min(level, 6)} {text}"
    if "list" in style.casefold() or "danh sách" in style.casefold():
        return f"- {text}"
    return text


def _table(table: Table) -> list[str]:
    rows = []
    for row in table.rows:
        cells = [" ".join(c.text.split()) for c in row.cells]
        rows.append("| " + " | ".join(cells) + " |")
    if len(rows) > 1:
        rows.insert(1, "|" + "---|" * len(table.rows[0].cells))
    return rows


def docx_to_markdown(data: bytes) -> str:
    document = Document(io.BytesIO(data))
    lines: list[str] = []
    for child in document.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            lines.append(_paragraph(Paragraph(child, document)))
            lines.append("")
        elif tag == "tbl":
            lines.extend(_table(Table(child, document)))
            lines.append("")
    return "\n".join(lines)
