"""Giới hạn tần suất theo cửa sổ trượt trong bộ nhớ của tiến trình (mỗi bản sao api đếm riêng)."""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable

from fastapi import Depends, Request

from .problems import Problem


class Limiter:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._hits: dict[tuple[str, str], deque[float]] = {}

    def retry_after(self, key: tuple[str, str], limit: int, window: float) -> int | None:
        now = self._clock()
        hits = self._hits.setdefault(key, deque())
        while hits and hits[0] <= now - window:
            hits.popleft()
        if len(hits) >= limit:
            return max(1, int(hits[0] + window - now) + 1)
        hits.append(now)
        return None


def client_of(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def limit(name: str, count: int, window: float) -> Callable[[Request], None]:
    def check(request: Request) -> None:
        if not request.app.state.settings.rate_limit:
            return
        limiter: Limiter = request.app.state.limiter
        wait = limiter.retry_after((name, client_of(request)), count, window)
        if wait is not None:
            raise Problem(429, f"Quá nhiều yêu cầu, thử lại sau {wait} giây", retry_after=wait)

    return check


def writes(request: Request) -> None:
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        limit("write", 240, 60)(request)


WriteLimit = Depends(writes)
