"""Kiểm file upload: kích thước, loại thật theo nội dung, zip bomb, tên file an toàn."""

from __future__ import annotations

import hashlib
import io
import json
import re
import unicodedata
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import PurePosixPath

import yaml

from .rank import kind_of

MAX_ZIP_ENTRIES = 2000
MAX_ZIP_TOTAL = 200 * 1024 * 1024
MAX_ZIP_RATIO = 200
SAFE_NAME = re.compile(r"[^\w .()\-]", re.UNICODE)
MAGIC = {
    "pdf": lambda b: b.startswith(b"%PDF-"),
    "image": lambda b: (
        b.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff"))
        or (b[:4] == b"RIFF" and b[8:12] == b"WEBP")
    ),
}
MEDIA_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


class UploadRejected(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class ValidFile:
    kind: str
    name: str
    sha256: str
    size: int


def safe_name(name: str) -> str:
    base = PurePosixPath(name.replace("\\", "/")).name
    base = unicodedata.normalize("NFC", base)
    base = SAFE_NAME.sub("_", base).strip(" .")
    if not base:
        raise UploadRejected("bad_name", "tên file không hợp lệ")
    return base[:200]


def check_zip(data: bytes) -> None:
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise UploadRejected("bad_zip", "file zip hỏng") from exc
    infos = archive.infolist()
    if len(infos) > MAX_ZIP_ENTRIES:
        raise UploadRejected("zip_bomb", "zip có quá nhiều mục")
    total = 0
    for info in infos:
        parts = PurePosixPath(info.filename.replace("\\", "/")).parts
        if info.filename.startswith(("/", "\\")) or ".." in parts:
            raise UploadRejected("path_traversal", "zip chứa đường dẫn nguy hiểm")
        total += info.file_size
        if info.compress_size and info.file_size / info.compress_size > MAX_ZIP_RATIO:
            raise UploadRejected("zip_bomb", "tỉ lệ nén bất thường")
    if total > MAX_ZIP_TOTAL:
        raise UploadRejected("zip_bomb", "dung lượng giải nén quá lớn")
    names = {i.filename for i in infos}
    if "word/document.xml" not in names or "[Content_Types].xml" not in names:
        raise UploadRejected("unsupported", "zip không phải docx")


def _text_kind(name: str, data: bytes) -> str:
    if b"\x00" in data:
        raise UploadRejected("binary", "file nhị phân không được hỗ trợ")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise UploadRejected("encoding", "file văn bản phải là UTF-8") from exc
    kind = kind_of(name)
    if kind == "json":
        _parse(lambda: json.loads(text), "json không hợp lệ")
    elif kind == "yaml":
        _parse(lambda: yaml.safe_load(text), "yaml không hợp lệ")
    elif kind not in ("md", "txt"):
        raise UploadRejected("mismatch", "đuôi file không khớp nội dung")
    return kind


def _parse(parse: Callable[[], object], message: str) -> None:
    try:
        parse()
    except (ValueError, yaml.YAMLError) as exc:
        raise UploadRejected("invalid", message) from exc


def detect_kind(name: str, data: bytes) -> str:
    ext_kind = kind_of(name)
    if data.startswith(b"PK\x03\x04"):
        check_zip(data)
        kind = "docx"
    elif MAGIC["pdf"](data):
        kind = "pdf"
    elif MAGIC["image"](data):
        kind = "image"
    else:
        return _text_kind(name, data)
    if ext_kind != kind:
        raise UploadRejected("mismatch", "đuôi file không khớp nội dung")
    return kind


def validate_upload(name: str, data: bytes, max_bytes: int) -> ValidFile:
    if not data:
        raise UploadRejected("empty", "file rỗng")
    if len(data) > max_bytes:
        raise UploadRejected("too_large", f"file vượt quá {max_bytes} byte")
    clean = safe_name(name)
    kind = detect_kind(clean, data)
    return ValidFile(kind, clean, hashlib.sha256(data).hexdigest(), len(data))
