"""Kiểm tra nhẹ kết nối của các agent đang gán vai trò, có cache ngắn."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from sqlalchemy.orm import Session

from ..llm import LLMConfig, LLMError, LLMProvider, Profile
from ..llm.profile import Role
from ..settings import Settings
from .llm_settings import effective_config

TTL_SECONDS = 15.0
CHECKED_ROLES: tuple[Role, ...] = ("extractor", "guard_llm")
Builder = Callable[[Profile, LLMConfig | None], LLMProvider]
State = Literal["connected", "failed"]


@dataclass(frozen=True)
class AgentStatus:
    profile: str
    model: str
    roles: list[str]
    state: State
    error: str | None
    latency_ms: int


class StatusCache:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._items: dict[str, tuple[float, AgentStatus]] = {}

    def get(self, key: str) -> AgentStatus | None:
        hit = self._items.get(key)
        if hit and self._clock() - hit[0] < TTL_SECONDS:
            return hit[1]
        return None

    def clear(self) -> None:
        self._items.clear()

    def put(self, key: str, value: AgentStatus) -> None:
        self._items[key] = (self._clock(), value)


def _probe(profile: Profile, config: LLMConfig, build: Builder, roles: list[str]) -> AgentStatus:
    started = time.perf_counter()
    try:
        build(profile, config).ping()
        state: State = "connected"
        error = None
    except LLMError as exc:
        state, error = "failed", str(exc).replace(profile.api_key or "\0", "***")[:400]
    latency = round((time.perf_counter() - started) * 1000)
    return AgentStatus(profile.name, profile.model, roles, state, error, latency)


def agent_statuses(
    session: Session, settings: Settings, build: Builder, cache: StatusCache
) -> list[AgentStatus]:
    config, _ = effective_config(session, settings)
    by_profile: dict[str, list[str]] = {}
    for role in CHECKED_ROLES:
        if role in config.roles:
            by_profile.setdefault(config.roles[role], []).append(role)
    found = []
    for name, roles in by_profile.items():
        key = f"{name}|{config.profiles[name].model}|{config.profiles[name].base_url}"
        status = cache.get(key)
        if status is None:
            status = _probe(config.profiles[name], config, build, roles)
            cache.put(key, status)
        found.append(status)
    return found
