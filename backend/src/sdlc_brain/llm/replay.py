"""Provider phát lại phản hồi ghi sẵn trong file JSON, dùng cho demo offline và test e2e.

File là danh sách {"when": "<chuỗi trong phần user>", "response": <JSON>}; mục khớp đầu tiên thắng.
"""

from __future__ import annotations

import json
from pathlib import Path

from .errors import LLMError
from .fake import FakeProvider
from .types import Request


def replay_provider(path: Path) -> FakeProvider:
    entries = json.loads(path.read_text(encoding="utf-8"))

    def respond(request: Request) -> str:
        for entry in entries:
            if entry["when"] in request.user:
                return json.dumps(entry["response"], ensure_ascii=False)
        raise LLMError(f"không có phản hồi ghi sẵn cho yêu cầu: {request.user[:80]!r}")

    return FakeProvider(respond)
