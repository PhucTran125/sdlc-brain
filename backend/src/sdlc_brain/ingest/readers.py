from __future__ import annotations

from pathlib import Path

from ..core.segment import Segment, segment_text
from .rank import kind_of

TEXT_KINDS = {"md", "txt", "yaml", "json"}


class UnsupportedFile(ValueError):
    pass


def read_segments(path: Path, *, name: str | None = None, start: int = 1) -> list[Segment]:
    label = name or path.name
    kind = kind_of(label)
    if kind not in TEXT_KINDS:
        raise UnsupportedFile(f"chưa hỗ trợ đọc loại file của {label}")
    return segment_text(label, path.read_text(encoding="utf-8"), start=start)
