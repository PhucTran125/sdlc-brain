from __future__ import annotations

import re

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


def ambiguous_terms(text: str, terms: list[str]) -> list[str]:
    lowered = text.casefold()
    found = []
    for term in terms:
        pattern = rf"(?<!\w){re.escape(term.casefold())}(?!\w)"
        if re.search(pattern, lowered):
            found.append(term)
    return found
