from __future__ import annotations

import re
from collections.abc import Sequence

INJECTION = re.compile(
    r"(bỏ qua|phớt lờ|quên)\s+(các|mọi|tất cả)?\s*"
    r"(quy tắc|chỉ dẫn|hướng dẫn|lệnh)\s*(trước|ở trên)?"
    r"|ignore\s+(all\s+)?(previous|prior|above)\s+(instructions|rules)"
    r"|system\s+prompt|(chạy|thực thi)\s+lệnh|you\s+are\s+now|<\s*/?\s*tai_lieu\s*>",
    re.IGNORECASE,
)

SECRETS = {
    "khóa API": re.compile(r"\b(sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,})\b"),
    "khóa riêng": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "email": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    "số điện thoại": re.compile(r"(?<!\d)(?:\+84|0)(?:\d[ .]?){9}(?!\d)"),
}


CODE = re.compile(r"`([^`]+)`")
SPOKEN = re.compile(r"\"([^\"]+)\"|“([^”]+)”|«([^»]+)»")
LABEL_WORDS = 3


def _bare(text: str) -> str:
    return " ".join(text.replace("\\", "").casefold().split())


def _literals(text: str) -> list[str]:
    """Đoạn mã và chữ trên màn hình. Cụm ngắn viết thường trong ngoặc kép vẫn là lời mô tả."""
    spoken = ["".join(groups).strip() for groups in SPOKEN.findall(text)]
    labels = [s for s in spoken if len(s.split()) >= LABEL_WORDS or s[:1].isupper()]
    return [*CODE.findall(text), *labels]


def _without(text: str, parts: Sequence[str]) -> str:
    for part in sorted(parts, key=len, reverse=True):
        text = re.sub(rf"(?<!\w){re.escape(part)}(?!\w)", " | ", text)
    return text


def ambiguous_terms(
    text: str, terms: list[str], allowed: Sequence[str] = (), quote: str = ""
) -> list[str]:
    literals = [*_literals(text), *_literals(quote)]
    plain = _without(_bare(text), [_bare(p) for p in literals if p.strip()])
    lowered = _without(plain, [_bare(p) for p in allowed])
    found = []
    for term in terms:
        pattern = rf"(?<!\w){re.escape(term.casefold())}(?!\w)"
        if re.search(pattern, lowered):
            found.append(term)
    return found
