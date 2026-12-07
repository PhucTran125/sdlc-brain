from __future__ import annotations

import io

from pypdf import PdfReader

from ..core.segment import Segment
from ..core.text import normalize


class NoTextLayer(ValueError):
    pass


def pdf_segments(raw: str, data: bytes, start: int) -> list[Segment]:
    reader = PdfReader(io.BytesIO(data))
    segments: list[Segment] = []
    for number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        for block in text.split("\n\n"):
            body = normalize(block)
            if not body:
                continue
            segments.append(
                Segment(
                    id=f"S-{start + len(segments):04d}",
                    raw=raw,
                    order=len(segments),
                    kind="paragraph",
                    text=body,
                    line_start=number,
                    line_end=number,
                    heading_path=[f"Trang {number}"],
                    where=f"trang {number}",
                )
            )
    if not segments:
        raise NoTextLayer("PDF không có lớp văn bản (cần OCR hoặc vision)")
    return segments
