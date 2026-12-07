"""Profile LLM, vai trò và chính sách (config/llm.yaml)."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, ValidationError, model_validator

from .errors import ConfigError

StructuredOutput = Literal["native_schema", "json_mode", "none"]
PromptCache = Literal["explicit", "automatic_prefix", "none"]
Role = Literal["extractor", "guard_llm", "light"]


class Capabilities(BaseModel):
    structured_output: StructuredOutput = "none"
    prompt_cache: PromptCache = "none"
    context_tokens: int = 32768
    vision: bool = False
    sampling_params: bool = False


class Limits(BaseModel):
    max_concurrency: int = 2
    timeout_s: float = 300.0


class Pricing(BaseModel):
    input_per_mtok: float = 0.0
    output_per_mtok: float = 0.0
    cache_read_per_mtok: float = 0.0
    cache_write_per_mtok: float = 0.0


class Profile(BaseModel):
    name: str = ""
    adapter: Literal["anthropic", "openai_compatible", "fake"]
    model: str
    base_url: str | None = None
    api_key_env: str | None = None
    api_key: str | None = Field(default=None, exclude=True, repr=False)
    data_leaves_premises: bool = True
    refusal_fallback: bool = False
    capabilities: Capabilities = Capabilities()
    limits: Limits = Limits()
    pricing: Pricing = Pricing()

    @model_validator(mode="after")
    def _check(self) -> Profile:
        if self.adapter == "openai_compatible" and not self.base_url:
            raise ValueError("openai_compatible cần base_url")
        return self


class Policy(BaseModel):
    local_only: bool = False


class LLMConfig(BaseModel):
    profiles: dict[str, Profile]
    roles: dict[Role, str]
    policy: Policy = Policy()

    @model_validator(mode="after")
    def _check(self) -> LLMConfig:
        for name, p in self.profiles.items():
            p.name = name
        for role, pname in self.roles.items():
            if pname not in self.profiles:
                raise ValueError(f"vai trò {role} trỏ tới profile không tồn tại: {pname}")
        return self

    def profile_for(self, role: Role) -> Profile:
        if role not in self.roles:
            raise ConfigError(f"chưa gán profile cho vai trò {role}")
        return self.check_policy(self.profiles[self.roles[role]], role)

    def check_policy(self, profile: Profile, role: str = "") -> Profile:
        if self.policy.local_only and profile.data_leaves_premises:
            raise ConfigError(
                f"local_only bật: profile {profile.name!r} gửi dữ liệu ra ngoài"
                + (f" (vai trò {role})" if role else "")
            )
        return profile

    def validate_all(self) -> None:
        for role in self.roles:
            self.profile_for(role)


def load_config(path: str | Path) -> LLMConfig:
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        cfg = LLMConfig.model_validate(data)
    except (OSError, yaml.YAMLError, ValidationError) as e:
        raise ConfigError(f"không đọc được cấu hình LLM {path}: {e}") from e
    cfg.validate_all()
    return cfg
