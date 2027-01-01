"""Nguồn AI của máy chủ: chỉ có bản phát lại để demo, máy chủ không giữ khóa AI nào."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ..extract.prompts import PROMPT_VERSION
from ..guard.llm_layer import GUARD_PROMPT_VERSION
from ..llm import ConfigError, FakeProvider, LLMProvider, Meter, MeteredProvider
from ..llm.replay import replay_provider
from ..settings import Settings

NO_AI = "máy chủ không chạy AI; việc chuẩn hóa do agent của người dùng làm"


@dataclass
class Providers:
    extractor: LLMProvider
    guard: LLMProvider | None
    vision: LLMProvider | None = None


ProviderFactory = Callable[[Meter], Providers]


def versions() -> tuple[str, str]:
    return PROMPT_VERSION, GUARD_PROMPT_VERSION


def demo_factory(replay: str) -> ProviderFactory:
    entries = replay_provider(Path(replay))
    quiet = FakeProvider(lambda request: json.dumps({"findings": []}))

    def make(meter: Meter) -> Providers:
        return Providers(MeteredProvider(entries, meter), MeteredProvider(quiet, meter))

    return make


def no_ai(meter: Meter) -> Providers:
    raise ConfigError(NO_AI)


def server_factory(settings: Settings) -> ProviderFactory | None:
    return demo_factory(settings.demo_replay) if settings.demo_replay else None


def worker_factory(settings: Settings) -> ProviderFactory:
    return server_factory(settings) or no_ai
