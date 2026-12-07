"""Cấp id cho mục KB. Id luôn do code cấp, không do LLM."""

from __future__ import annotations

import re
from collections.abc import Iterable

from .text import slugify

NUMERIC_TYPES = {"RULE": 4, "FEAT": 4, "TC": 4, "Q": 4}
SLUG_TYPES = {"TERM", "ACT", "PROC", "ENT"}

_NUM_ID = re.compile(r"^(RULE|FEAT|TC|Q)-(\d+)$")


class IdAllocator:
    def __init__(self, existing: Iterable[str] = ()) -> None:
        self._used: set[str] = set(existing)
        self._counters: dict[str, int] = {}
        for ident in self._used:
            m = _NUM_ID.match(ident)
            if m:
                t, n = m.group(1), int(m.group(2))
                self._counters[t] = max(self._counters.get(t, 0), n)

    def allocate(self, item_type: str, title: str = "") -> str:
        if item_type in NUMERIC_TYPES:
            n = self._counters.get(item_type, 0) + 1
            self._counters[item_type] = n
            ident = f"{item_type}-{n:0{NUMERIC_TYPES[item_type]}d}"
        elif item_type in SLUG_TYPES:
            base = f"{item_type}-{slugify(title)}"
            ident, k = base, 2
            while ident in self._used:
                ident = f"{base}-{k}"
                k += 1
        else:
            raise ValueError(f"loại mục không hỗ trợ: {item_type}")
        self._used.add(ident)
        return ident

    @staticmethod
    def ac_id(feat_id: str, index: int) -> str:
        return f"AC-{feat_id}-{index}"
