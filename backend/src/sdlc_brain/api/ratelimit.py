"""Giới hạn tần suất theo cửa sổ trượt trong bộ nhớ của tiến trình (mỗi bản sao api đếm riêng)."""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

from fastapi import Depends, Request

from .problems import Problem

SWEEP_KEYS = 5_000
SWEEP_SECONDS = 60.0


@dataclass
class _Bucket:
    window: float
    hits: deque[float] = field(default_factory=deque)


class Limiter:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._buckets: dict[tuple[str, str], _Bucket] = {}
        self._swept = clock()
        self._lock = threading.Lock()

    def __len__(self) -> int:
        return len(self._buckets)

    def _sweep(self, now: float) -> None:
        if len(self._buckets) < SWEEP_KEYS or now - self._swept < SWEEP_SECONDS:
            return
        self._swept = now
        self._buckets = {
            key: b for key, b in self._buckets.items() if b.hits and b.hits[-1] > now - b.window
        }

    def retry_after(self, key: tuple[str, str], limit: int, window: float) -> int | None:
        with self._lock:
            now = self._clock()
            self._sweep(now)
            hits = self._buckets.setdefault(key, _Bucket(window)).hits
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


def spend(request: Request, key: tuple[str, str], count: int, window: float) -> None:
    if not request.app.state.settings.rate_limit:
        return
    limiter: Limiter = request.app.state.limiter
    wait = limiter.retry_after(key, count, window)
    if wait is not None:
        raise Problem(429, f"Quá nhiều yêu cầu, thử lại sau {wait} giây", retry_after=wait)


def writes(request: Request) -> None:
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        spend(request, ("write", client_of(request)), 240, 60)


WriteLimit = Depends(writes)
