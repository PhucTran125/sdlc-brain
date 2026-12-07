"""Cache kết quả LLM theo (đầu vào, profile, model, phiên bản prompt): ADR-0008."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Protocol

from .base import LLMProvider
from .types import Request, Response, Usage


class ResultCache(Protocol):
    def get(self, key: str) -> Response | None: ...

    def put(self, key: str, response: Response) -> None: ...


class MemoryCache:
    def __init__(self) -> None:
        self.items: dict[str, Response] = {}

    def get(self, key: str) -> Response | None:
        return self.items.get(key)

    def put(self, key: str, response: Response) -> None:
        self.items[key] = response


class FileCache:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)

    def get(self, key: str) -> Response | None:
        path = self.directory / f"{key}.json"
        if not path.exists():
            return None
        return Response.model_validate_json(path.read_text(encoding="utf-8"))

    def put(self, key: str, response: Response) -> None:
        path = self.directory / f"{key}.json"
        tmp = path.with_suffix(".tmp")
        tmp.write_text(response.model_dump_json(), encoding="utf-8")
        tmp.replace(path)


def cache_key(request: Request, profile_name: str, model: str, version: str) -> str:
    payload = {
        "request": request.model_dump(by_alias=True),
        "profile": profile_name,
        "model": model,
        "version": version,
    }
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


class CachedProvider(LLMProvider):
    def __init__(self, inner: LLMProvider, cache: ResultCache, version: str) -> None:
        super().__init__(inner.profile)
        self.inner = inner
        self.cache = cache
        self.version = version
        self.hits = 0

    def _complete(self, request: Request) -> Response:
        key = cache_key(request, self.profile.name, self.profile.model, self.version)
        cached = self.cache.get(key)
        if cached is not None:
            self.hits += 1
            return cached.model_copy(update={"cached": True, "usage": Usage()})
        response = self.inner.complete(request)
        self.cache.put(key, response)
        return response
