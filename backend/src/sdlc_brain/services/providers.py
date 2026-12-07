"""Dựng provider theo cấu hình: bọc cache theo hash và đo ngân sách cho mỗi bài nộp."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Engine

from ..db.cache import PgCache
from ..extract.prompts import PROMPT_VERSION
from ..guard.llm_layer import GUARD_PROMPT_VERSION
from ..llm import (
    CachedProvider,
    FakeProvider,
    LLMProvider,
    Meter,
    MeteredProvider,
    build_provider,
    load_config,
)
from ..llm.profile import Role
from ..llm.replay import replay_provider
from ..settings import Settings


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


def config_factory(settings: Settings, engine: Engine) -> ProviderFactory:
    if settings.demo_replay:
        return demo_factory(settings.demo_replay)
    config = load_config(settings.llm_config)
    cache = PgCache(engine)

    def wrap(role: Role, meter: Meter, version: str) -> LLMProvider:
        base = build_provider(config.profile_for(role), config)
        return MeteredProvider(CachedProvider(base, cache, version), meter)

    def make(meter: Meter) -> Providers:
        extractor = wrap("extractor", meter, PROMPT_VERSION)
        guard = (
            wrap("guard_llm", meter, GUARD_PROMPT_VERSION) if "guard_llm" in config.roles else None
        )
        vision = extractor if extractor.profile.capabilities.vision else None
        return Providers(extractor, guard, vision)

    return make
