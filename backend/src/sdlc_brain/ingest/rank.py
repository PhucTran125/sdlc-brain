"""Hạng nguồn mặc định theo loại file (ADR-0006): số nhỏ hơn là đáng tin hơn."""

from __future__ import annotations

RANK_BY_KIND = {
    "note": 1,
    "ba-answer": 1,
    "openapi": 2,
    "json": 2,
    "yaml": 2,
    "md": 3,
    "txt": 3,
    "docx": 4,
    "pdf": 4,
    "image": 5,
}

SUFFIX_KIND = {
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".md": "md",
    ".markdown": "md",
    ".txt": "txt",
    ".docx": "docx",
    ".pdf": "pdf",
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".webp": "image",
}


def kind_of(name: str) -> str | None:
    dot = name.rfind(".")
    return SUFFIX_KIND.get(name[dot:].lower()) if dot >= 0 else None


def source_rank(name: str, kind: str | None = None) -> int:
    return RANK_BY_KIND.get(kind or kind_of(name) or "", 4)
