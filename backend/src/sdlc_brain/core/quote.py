"""Kiểm quote do LLM trả về có thật sự nằm trong đoạn nguồn hay không.

Quy tắc (xem docs/phase1-plan.md mục 6.1):
- exact: quote là chuỗi con của đoạn sau khi chuẩn hóa.
- fuzzy: khớp theo từ >= ngưỡng (mặc định 0,9); giữ lại nhưng luôn gắn cờ.
- too_short: dưới số ký tự tối thiểu nên không đủ làm bằng chứng.
- none: không khớp.
Kết quả do code tính, không bao giờ lấy từ LLM.
"""

from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Literal

from .text import normalize

MatchKind = Literal["exact", "fuzzy", "none", "too_short"]

MIN_QUOTE_CHARS = 12
FUZZY_THRESHOLD = 0.9


@dataclass(frozen=True)
class QuoteMatch:
    kind: MatchKind
    score: float

    @property
    def verified(self) -> bool:
        return self.kind in ("exact", "fuzzy")


def _fuzzy_score(quote_tokens: list[str], seg_tokens: list[str]) -> float:
    n = len(quote_tokens)
    if n == 0 or not seg_tokens:
        return 0.0
    best = 0.0
    for size in {max(1, n - 1), n, n + 1}:
        if size > len(seg_tokens):
            size = len(seg_tokens)
        for start in range(0, len(seg_tokens) - size + 1):
            window = seg_tokens[start : start + size]
            ratio = SequenceMatcher(None, quote_tokens, window, autojunk=False).ratio()
            best = max(best, ratio)
            if best == 1.0:
                return 1.0
    return best


def verify_quote(
    quote: str,
    segment_text: str,
    *,
    min_chars: int = MIN_QUOTE_CHARS,
    fuzzy_threshold: float = FUZZY_THRESHOLD,
) -> QuoteMatch:
    q = normalize(quote)
    s = normalize(segment_text)
    if len(q) < min_chars:
        return QuoteMatch("too_short", 0.0)
    if q in s:
        return QuoteMatch("exact", 1.0)
    score = _fuzzy_score(q.casefold().split(), s.casefold().split())
    if score >= fuzzy_threshold:
        return QuoteMatch("fuzzy", round(score, 3))
    return QuoteMatch("none", round(score, 3))
