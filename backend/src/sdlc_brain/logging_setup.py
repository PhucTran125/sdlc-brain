"""Log JSON một dòng, không bao giờ ghi nội dung tài liệu hay khóa API."""

from __future__ import annotations

import json
import logging
import re
import sys
from typing import Any

SECRET = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|Bearer\s+[A-Za-z0-9._\-]{8,}|glpat-[A-Za-z0-9_\-]{8,}"
    r"|github_pat_[A-Za-z0-9_]{8,}|gh[pousr]_[A-Za-z0-9]{8,})"
)
BLOCKED_KEYS = {"text", "quote", "content", "body", "document", "api_key", "token", "authorization"}
RESERVED = set(logging.LogRecord("", 0, "", 0, "", (), None).__dict__) | {"message", "asctime"}


def scrub(value: Any) -> Any:
    if isinstance(value, str):
        return SECRET.sub("[đã ẩn]", value)
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        data: dict[str, Any] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "msg": scrub(record.getMessage()),
        }
        for key, value in record.__dict__.items():
            if key in RESERVED or key.startswith("_"):
                continue
            data[key] = "[đã ẩn]" if key.lower() in BLOCKED_KEYS else scrub(value)
        if record.exc_info:
            data["exc"] = scrub(self.formatException(record.exc_info))
        return json.dumps(data, ensure_ascii=False, default=str)


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())
