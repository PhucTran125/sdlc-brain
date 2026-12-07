"""Lớp provider LLM mỏng, cấu hình theo vai trò."""

from __future__ import annotations

from .anthropic_adapter import AnthropicProvider
from .base import LLMProvider
from .budget import BudgetExceeded, Meter, MeteredProvider, cost_of
from .cache import CachedProvider, FileCache, MemoryCache, ResultCache
from .errors import ConfigError, InvalidOutputError, LLMError
from .fake import FakeProvider
from .json_output import complete_model, extract_json
from .openai_compatible import OpenAICompatibleProvider
from .profile import LLMConfig, Profile, load_config
from .schema import strict_schema
from .types import ImageInput, Message, Request, Response, Usage


def build_provider(profile: Profile, config: LLMConfig | None = None) -> LLMProvider:
    if config is not None:
        config.check_policy(profile)
    if profile.adapter == "anthropic":
        return AnthropicProvider(profile)
    if profile.adapter == "openai_compatible":
        return OpenAICompatibleProvider(profile)
    raise ConfigError("adapter fake chỉ dùng trực tiếp trong test: FakeProvider(...)")


__all__ = [
    "BudgetExceeded",
    "Meter",
    "MeteredProvider",
    "cost_of",
    "CachedProvider",
    "FileCache",
    "MemoryCache",
    "ResultCache",
    "ConfigError",
    "FakeProvider",
    "InvalidOutputError",
    "LLMConfig",
    "LLMError",
    "ImageInput",
    "LLMProvider",
    "Message",
    "Profile",
    "Request",
    "Response",
    "Usage",
    "build_provider",
    "complete_model",
    "extract_json",
    "load_config",
    "strict_schema",
]
