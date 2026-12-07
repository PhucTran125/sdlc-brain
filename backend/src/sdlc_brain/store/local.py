from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path
from typing import Protocol

SHA = re.compile(r"^[0-9a-f]{64}$")


class RawStore(Protocol):
    def put(self, sha256: str, data: bytes) -> str: ...

    def get(self, uri: str) -> bytes: ...


class LocalRawStore:
    prefix = "local:"

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, sha256: str) -> Path:
        if not SHA.match(sha256):
            raise ValueError("sha256 không hợp lệ")
        return self.root / sha256[:2] / sha256

    def put(self, sha256: str, data: bytes) -> str:
        path = self._path(sha256)
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=path.parent)
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            Path(tmp).replace(path)
            path.chmod(0o440)
        return f"{self.prefix}{sha256}"

    def get(self, uri: str) -> bytes:
        if not uri.startswith(self.prefix):
            raise ValueError("uri không thuộc kho local")
        return self._path(uri.removeprefix(self.prefix)).read_bytes()
