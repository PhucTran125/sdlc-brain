"""Máy khách HTTP dùng chung: thử lại lỗi tạm, không ghi token vào log hay thông báo lỗi."""

from __future__ import annotations

import time
from typing import Any

import httpx

from .base import GitHostError

RETRY_STATUS = {429, 500, 502, 503, 504}
ATTEMPTS = 3


class Api:
    def __init__(
        self, base_url: str, headers: dict[str, str], transport: httpx.BaseTransport | None = None
    ) -> None:
        self.client = httpx.Client(
            base_url=base_url, headers=headers, transport=transport, timeout=30.0
        )

    def call(self, method: str, path: str, **kwargs: Any) -> Any:
        resp = self.request(method, path, **kwargs)
        return resp.json() if resp.content else None

    def request(
        self, method: str, path: str, *, attempts: int = ATTEMPTS, **kwargs: Any
    ) -> httpx.Response:
        for attempt in range(attempts):
            try:
                resp = self.client.request(method, path, **kwargs)
            except httpx.TransportError as exc:
                if attempt == attempts - 1:
                    raise GitHostError(
                        f"không kết nối được Git host: {type(exc).__name__}"
                    ) from exc
            else:
                if resp.status_code not in RETRY_STATUS or attempt == attempts - 1:
                    return self._checked(resp, method, path)
            time.sleep(0.2 * 2**attempt)
        raise GitHostError("hết lượt thử")

    @staticmethod
    def _checked(resp: httpx.Response, method: str, path: str) -> httpx.Response:
        if resp.status_code >= 300:
            raise GitHostError(f"{method} {path} trả {resp.status_code}", resp.status_code)
        return resp

    def alive(self, path: str) -> bool:
        try:
            self.request("GET", path)
        except GitHostError as exc:
            return exc.status != 401
        return True
