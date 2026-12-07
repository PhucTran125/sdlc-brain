"""Đo token, chi phí và áp trần ngân sách cho một lượt chạy."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field

from .base import LLMProvider
from .errors import LLMError
from .profile import Pricing
from .types import Request, Response, Usage

MTOK = 1_000_000


class BudgetExceeded(LLMError):
    pass


def cost_of(usage: Usage, pricing: Pricing) -> float:
    return (
        usage.input_tokens * pricing.input_per_mtok
        + usage.output_tokens * pricing.output_per_mtok
        + usage.cache_read_tokens * pricing.cache_read_per_mtok
        + usage.cache_write_tokens * pricing.cache_write_per_mtok
    ) / MTOK


@dataclass
class Meter:
    budget_usd: float | None = None
    usage: Usage = field(default_factory=Usage)
    cost_usd: float = 0.0
    calls: int = 0
    warned: bool = False
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def add(self, usage: Usage, pricing: Pricing) -> None:
        with self._lock:
            self.usage = self.usage + usage
            self.cost_usd += cost_of(usage, pricing)
            self.calls += 1

    @property
    def exceeded(self) -> bool:
        return self.budget_usd is not None and self.cost_usd >= self.budget_usd


class MeteredProvider(LLMProvider):
    def __init__(self, inner: LLMProvider, meter: Meter) -> None:
        super().__init__(inner.profile)
        self.inner = inner
        self.meter = meter

    def _complete(self, request: Request) -> Response:
        if self.meter.exceeded:
            self.meter.warned = True
            raise BudgetExceeded(
                f"vượt ngân sách {self.meter.budget_usd} USD (đã dùng {self.meter.cost_usd:.4f})"
            )
        response = self.inner.complete(request)
        self.meter.add(response.usage, self.profile.pricing)
        return response
