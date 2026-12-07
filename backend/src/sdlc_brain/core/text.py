"""Chuẩn hóa văn bản dùng chung cho tách đoạn và kiểm quote."""

from __future__ import annotations

import re
import unicodedata

_QUOTE_MAP = str.maketrans(
    {
        "“": '"',
        "”": '"',
        "„": '"',
        "‟": '"',
        "«": '"',
        "»": '"',
        "‘": "'",
        "’": "'",
        "‚": "'",
        "‛": "'",
        "–": "-",
        "—": "-",
        "−": "-",
        "…": "...",
        " ": " ",
        " ": " ",
        " ": " ",
    }
)
_ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍⁠﻿"))
_WS = re.compile(r"\s+")


def normalize(text: str) -> str:
    """NFC, thống nhất nháy/gạch kiểu Word, bỏ ký tự rộng bằng 0, gộp khoảng trắng.

    Không đổi chữ hoa/thường và không bỏ dấu tiếng Việt.
    """
    text = unicodedata.normalize("NFC", text)
    text = text.translate(_ZERO_WIDTH).translate(_QUOTE_MAP)
    return _WS.sub(" ", text).strip()


def slugify(text: str) -> str:
    """'Trưởng phòng' -> 'truong-phong' (dùng cho id kiểu ACT-truong-phong)."""
    text = unicodedata.normalize("NFC", text).replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text or "item"
