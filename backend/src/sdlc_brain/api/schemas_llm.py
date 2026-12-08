"""Mô hình dữ liệu của màn hình cấu hình LLM. Khóa API chỉ đi vào, không bao giờ đi ra."""

from __future__ import annotations

import datetime as dt
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..llm.profile import PromptCache, StructuredOutput


class ProfileIn(BaseModel):
    adapter: Literal["anthropic", "openai_compatible"]
    model: str = Field(min_length=1, max_length=200)
    base_url: str | None = Field(default=None, max_length=500, pattern=r"^https?://\S+$")
    api_key: str | None = Field(default=None, max_length=1000)
    clear_key: bool = False
    api_key_env: str | None = Field(
        default=None, max_length=100, pattern=r"^[A-Za-z_][A-Za-z0-9_]*$"
    )
    data_leaves_premises: bool = True
    refusal_fallback: bool = False
    structured_output: StructuredOutput = "none"
    prompt_cache: PromptCache = "none"
    context_tokens: int = Field(default=32768, ge=1024, le=10_000_000)
    vision: bool = False
    sampling_params: bool = False
    max_concurrency: int = Field(default=2, ge=1, le=64)
    timeout_s: float = Field(default=300.0, ge=5, le=3600)
    input_per_mtok: float = Field(default=0.0, ge=0)
    output_per_mtok: float = Field(default=0.0, ge=0)
    cache_read_per_mtok: float = Field(default=0.0, ge=0)
    cache_write_per_mtok: float = Field(default=0.0, ge=0)


class ProfileCreate(ProfileIn):
    name: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]{0,63}$")


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: str
    adapter: str
    model: str
    base_url: str | None
    key: Literal["stored", "env", "none"]
    key_hint: str | None
    api_key_env: str | None
    data_leaves_premises: bool
    refusal_fallback: bool
    structured_output: str
    prompt_cache: str
    context_tokens: int
    vision: bool
    sampling_params: bool
    max_concurrency: int
    timeout_s: float
    input_per_mtok: float
    output_per_mtok: float
    cache_read_per_mtok: float
    cache_write_per_mtok: float


class RolesIn(BaseModel):
    extractor: str | None
    guard_llm: str | None = None
    light: str | None = None
    local_only: bool = False


class QualificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    profile: str
    role: str
    prompt_version: str
    state: str
    results: dict[str, Any]
    at: dt.datetime


class LlmSettingsOut(BaseModel):
    source: Literal["db", "file"]
    demo_mode: bool
    in_container: bool
    can_store_keys: bool
    is_admin: bool
    profiles: list[ProfileOut]
    extractor: str | None
    guard_llm: str | None
    light: str | None
    local_only: bool
    qualifications: list[QualificationOut]
    qualify_pending: bool
    qualify_error: str | None


class TestOut(BaseModel):
    ok: bool
    latency_ms: int
    structured_ok: bool | None
    model: str | None
    error: str | None


class AgentStatusOut(BaseModel):
    profile: str
    model: str
    roles: list[str]
    state: Literal["connected", "failed"]
    error: str | None
    latency_ms: int


class StatusOut(BaseModel):
    demo_mode: bool
    agents: list[AgentStatusOut]
