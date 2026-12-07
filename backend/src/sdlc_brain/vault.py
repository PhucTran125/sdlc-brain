"""Mã hóa khóa API lưu trong DB: Fernet với khóa dẫn xuất (HKDF) từ KB_SECRET_KEY."""

from __future__ import annotations

import base64

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from .llm.errors import ConfigError

MIN_SECRET = 32


class VaultError(ConfigError):
    pass


def _fernet(secret: str | None) -> Fernet:
    if not secret or len(secret) < MIN_SECRET:
        raise VaultError(f"cần đặt KB_SECRET_KEY dài ít nhất {MIN_SECRET} ký tự để lưu khóa API")
    raw = HKDF(hashes.SHA256(), 32, salt=None, info=b"sdlc-brain/llm-api-key").derive(
        secret.encode()
    )
    return Fernet(base64.urlsafe_b64encode(raw))


def seal(plain: str, secret: str | None) -> str:
    return _fernet(secret).encrypt(plain.encode()).decode()


def unseal(token: str, secret: str | None) -> str:
    try:
        return _fernet(secret).decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise VaultError("không giải mã được khóa API: KB_SECRET_KEY đã đổi?") from exc


def hint(plain: str) -> str:
    return f"…{plain[-4:]}" if len(plain) >= 12 else "…"
