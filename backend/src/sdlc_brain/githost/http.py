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
        for attempt in range(ATTEMPTS):
            try:
                resp = self.client.request(method, path, **kwargs)
            except httpx.TransportError as exc:
                if attempt == ATTEMPTS - 1:
                    raise GitHostError(
                        f"không kết nối được Git host: {type(exc).__name__}"
                    ) from exc
            else:
                if resp.status_code not in RETRY_STATUS or attempt == ATTEMPTS - 1:
                    return self._parse(resp, method, path)
            time.sleep(0.2 * 2**attempt)
        raise GitHostError("hết lượt thử")

    @staticmethod
    def _parse(resp: httpx.Response, method: str, path: str) -> Any:
        if resp.status_code >= 400:
            raise GitHostError(f"{method} {path} trả {resp.status_code}")
        return resp.json() if resp.content else None
