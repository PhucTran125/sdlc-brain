"""Cấu hình LLM lưu trong DB (profile, khóa mã hóa, vai trò); DB trống thì dùng config/llm.yaml."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db.models import LlmProfileRow, LlmSetting
from ..llm import ConfigError, LLMConfig, Profile, load_config
from ..llm.profile import Capabilities, Limits, Policy, Pricing, Role
from ..settings import Settings
from ..vault import hint, seal, unseal

Source = Literal["db", "file"]
ROLES: tuple[Role, ...] = ("extractor", "guard_llm", "light")
NULLABLE = ("base_url", "api_key_env")
PLAIN_FIELDS = (
    "adapter",
    "model",
    "base_url",
    "api_key_env",
    "data_leaves_premises",
    "refusal_fallback",
    "structured_output",
    "prompt_cache",
    "context_tokens",
    "vision",
    "sampling_params",
    "max_concurrency",
    "timeout_s",
    "input_per_mtok",
    "output_per_mtok",
    "cache_read_per_mtok",
    "cache_write_per_mtok",
)


class SettingsError(Exception):
    pass


def row_to_profile(row: LlmProfileRow, secret: str | None) -> Profile:
    key = unseal(row.api_key_sealed, secret) if row.api_key_sealed else None
    return Profile(
        name=row.name,
        adapter=row.adapter,
        model=row.model,
        base_url=row.base_url,
        api_key_env=row.api_key_env,
        api_key=key,
        data_leaves_premises=row.data_leaves_premises,
        refusal_fallback=row.refusal_fallback,
        capabilities=Capabilities(
            structured_output=row.structured_output,
            prompt_cache=row.prompt_cache,
            context_tokens=row.context_tokens,
            vision=row.vision,
            sampling_params=row.sampling_params,
        ),
        limits=Limits(max_concurrency=row.max_concurrency, timeout_s=row.timeout_s),
        pricing=Pricing(
            input_per_mtok=row.input_per_mtok,
            output_per_mtok=row.output_per_mtok,
            cache_read_per_mtok=row.cache_read_per_mtok,
            cache_write_per_mtok=row.cache_write_per_mtok,
        ),
    )


def profile_rows(session: Session) -> list[LlmProfileRow]:
    return list(session.execute(select(LlmProfileRow).order_by(LlmProfileRow.name)).scalars())


def current_setting(session: Session) -> LlmSetting:
    row = session.get(LlmSetting, 1)
    if row is None:
        row = LlmSetting(id=1, local_only=False)
        session.add(row)
        session.flush()
    return row


def uses_db(session: Session) -> bool:
    return bool(session.execute(select(func.count()).select_from(LlmProfileRow)).scalar_one())


def file_config(settings: Settings) -> LLMConfig:
    if Path(settings.llm_config).is_file():
        return load_config(settings.llm_config)
    return LLMConfig(profiles={}, roles={})


def effective_config(session: Session, settings: Settings) -> tuple[LLMConfig, Source]:
    if not uses_db(session):
        return file_config(settings), "file"
    chosen = current_setting(session)
    profiles = {r.name: row_to_profile(r, settings.secret_key) for r in profile_rows(session)}
    roles: dict[Role, str] = {
        role: getattr(chosen, role) for role in ROLES if getattr(chosen, role)
    }
    config = LLMConfig(profiles=profiles, roles=roles, policy=Policy(local_only=chosen.local_only))
    return config, "db"


def key_state(row: LlmProfileRow) -> Literal["stored", "env", "none"]:
    if row.api_key_sealed:
        return "stored"
    if row.api_key_env:
        return "env"
    return "none"


def check_fields(fields: dict[str, Any]) -> None:
    try:
        Profile.model_validate(
            {
                "adapter": fields["adapter"],
                "model": fields["model"],
                "base_url": fields.get("base_url"),
            }
        )
    except ValueError as exc:
        raise SettingsError(str(exc)) from exc


def save_profile(
    session: Session,
    settings: Settings,
    name: str,
    fields: dict[str, Any],
    *,
    api_key: str | None,
    clear_key: bool,
) -> LlmProfileRow:
    check_fields(fields)
    row = session.get(LlmProfileRow, name)
    if row is None:
        row = LlmProfileRow(name=name)
        session.add(row)
    for field in PLAIN_FIELDS:
        if field in fields:
            value = fields[field]
            setattr(row, field, (value or None) if field in NULLABLE else value)
    if api_key:
        row.api_key_sealed = seal(api_key, settings.secret_key)
        row.key_hint = hint(api_key)
    elif clear_key:
        row.api_key_sealed = None
        row.key_hint = None
    session.flush()
    return row


def delete_profile(session: Session, name: str) -> None:
    row = session.get(LlmProfileRow, name)
    if row is None:
        raise SettingsError("Không có profile")
    chosen = current_setting(session)
    used = [role for role in ROLES if getattr(chosen, role) == name]
    if used:
        raise SettingsError(f"profile đang được gán cho vai trò {', '.join(used)}")
    session.delete(row)
    session.flush()


def set_roles(
    session: Session,
    roles: Mapping[Role, str | None],
    local_only: bool,
    user: str,
) -> LlmSetting:
    rows = {r.name: r for r in profile_rows(session)}
    for role, name in roles.items():
        if name is None:
            continue
        row = rows.get(name)
        if row is None:
            raise SettingsError(f"vai trò {role} trỏ tới profile không tồn tại: {name}")
        if local_only and row.data_leaves_premises:
            raise SettingsError(f"local_only bật nhưng profile {name} gửi dữ liệu ra ngoài")
    chosen = current_setting(session)
    for role in ROLES:
        setattr(chosen, role, roles.get(role))
    chosen.local_only = local_only
    chosen.updated_by = user
    session.flush()
    return chosen


def import_file(session: Session, settings: Settings, user: str) -> int:
    if uses_db(session):
        raise SettingsError("DB đã có profile")
    config = file_config(settings)
    for name, profile in config.profiles.items():
        fields = {
            "adapter": profile.adapter,
            "model": profile.model,
            "base_url": profile.base_url,
            "api_key_env": profile.api_key_env,
            "data_leaves_premises": profile.data_leaves_premises,
            "refusal_fallback": profile.refusal_fallback,
            "structured_output": profile.capabilities.structured_output,
            "prompt_cache": profile.capabilities.prompt_cache,
            "context_tokens": profile.capabilities.context_tokens,
            "vision": profile.capabilities.vision,
            "sampling_params": profile.capabilities.sampling_params,
            "max_concurrency": profile.limits.max_concurrency,
            "timeout_s": profile.limits.timeout_s,
            "input_per_mtok": profile.pricing.input_per_mtok,
            "output_per_mtok": profile.pricing.output_per_mtok,
            "cache_read_per_mtok": profile.pricing.cache_read_per_mtok,
            "cache_write_per_mtok": profile.pricing.cache_write_per_mtok,
        }
        save_profile(session, settings, name, fields, api_key=None, clear_key=False)
    set_roles(session, config.roles, config.policy.local_only, user)
    return len(config.profiles)


def require_ready(config: LLMConfig) -> None:
    if "extractor" not in config.roles:
        raise ConfigError("chưa gán profile cho vai trò extractor (Cài đặt → AI)")
