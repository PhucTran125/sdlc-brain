"""Lớp provider LLM mỏng, cấu hình theo vai trò."""

from __future__ import annotations

from .base import LLMProvider
from .errors import ConfigError, InvalidOutputError, LLMError
from .fake import FakeProvider
from .json_output import complete_model, extract_json
from .profile import LLMConfig, Profile, load_config
from .schema import strict_schema
from .types import Message, Request, Response, Usage


def build_provider(profile: Profile, config: LLMConfig | None = None) -> LLMProvider:
    """Dựng provider từ profile; áp chính sách local_only nếu có `config`."""
    if config is not None:
        config.check_policy(profile)
    if profile.adapter == "anthropic":
        from .anthropic_adapter import AnthropicProvider

        return AnthropicProvider(profile)
    if profile.adapter == "openai_compatible":
        from .openai_compatible import OpenAICompatibleProvider

        return OpenAICompatibleProvider(profile)
    raise ConfigError("adapter fake chỉ dùng trực tiếp trong test: FakeProvider(...)")


__all__ = [
    "ConfigError",
    "FakeProvider",
    "InvalidOutputError",
    "LLMConfig",
    "LLMError",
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
