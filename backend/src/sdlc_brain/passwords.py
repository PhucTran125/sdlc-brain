"""Mật khẩu: băm Argon2id dạng PHC, mật khẩu tạm và luật độ mạnh."""

from __future__ import annotations

import os
import secrets
import string
import unicodedata

from cryptography.exceptions import InvalidKey
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

MIN_LENGTH = 12
MAX_LENGTH = 128
TEMPORARY_LENGTH = 16
READABLE = "".join(c for c in string.ascii_letters + string.digits if c not in "0O1lI")


def _bytes(plain: str) -> bytes:
    return unicodedata.normalize("NFKC", plain).encode()


def hash_password(plain: str) -> str:
    kdf = Argon2id(salt=os.urandom(16), length=32, iterations=2, lanes=1, memory_cost=19456)
    return kdf.derive_phc_encoded(_bytes(plain))


def verify_password(plain: str, hashed: str) -> bool:
    try:
        Argon2id.verify_phc_encoded(_bytes(plain), hashed)
    except (InvalidKey, ValueError):
        return False
    return True


def temporary_password() -> str:
    return "".join(secrets.choice(READABLE) for _ in range(TEMPORARY_LENGTH))


def weakness(plain: str, code: str) -> str | None:
    text = unicodedata.normalize("NFKC", plain)
    if len(text) < MIN_LENGTH:
        return f"Mật khẩu cần ít nhất {MIN_LENGTH} ký tự"
    if len(text) > MAX_LENGTH:
        return f"Mật khẩu dài tối đa {MAX_LENGTH} ký tự"
    if unicodedata.normalize("NFKC", code).casefold() in text.casefold():
        return "Mật khẩu không được chứa mã nhân viên"
    if len(set(text)) < 5:
        return "Mật khẩu lặp lại quá ít ký tự khác nhau"
    return None
