"""Hạng nguồn mặc định theo loại file (ADR-0006, ADR-0017): số nhỏ hơn là đáng tin hơn.

Hạng 0 là tài liệu quyết định (tên tệp quyết định/đánh giá, hoặc từ 3 nhãn [Đã chốt]):
thắng mọi hạng khác."""

from __future__ import annotations

import re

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


DECISION_RANK = 0
DECIDED_LABEL = re.compile(r"\[\s*đã chốt", re.IGNORECASE)
DECISION_NAME = re.compile(r"quyet-dinh|decision|danh-gia", re.IGNORECASE)
MIN_DECIDED_LABELS = 3
TEXT_KINDS = ("md", "txt", "note")


def is_decision_text(text: str) -> bool:
    return len(DECIDED_LABEL.findall(text)) >= MIN_DECIDED_LABELS


def source_rank(name: str, kind: str | None = None, text: str | None = None) -> int:
    resolved = kind or kind_of(name) or ""
    decided = DECISION_NAME.search(name) or (text is not None and is_decision_text(text))
    if resolved in TEXT_KINDS and decided:
        return DECISION_RANK
    return RANK_BY_KIND.get(resolved, 4)
