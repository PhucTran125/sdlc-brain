"""Chạy thẩm định model guard bằng bộ lỗi cài sẵn và ghi kết quả vào llm_qualification."""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy.orm import Session

from ..db.models import LlmQualification
from ..evalset import evaluate
from ..evalset.qualify import record
from ..guard import GuardConfig
from ..guard.llm_layer import GUARD_PROMPT_VERSION
from ..llm import LLMConfig, LLMProvider, Profile, build_provider
from ..settings import Settings
from .llm_settings import effective_config

Builder = Callable[[Profile, LLMConfig | None], LLMProvider]


def run_qualification(
    session: Session,
    settings: Settings,
    guard_cfg: GuardConfig,
    build: Builder = build_provider,
) -> LlmQualification:
    config, _ = effective_config(session, settings)
    profile = config.profile_for("guard_llm")
    report = evaluate(guard_cfg, build(profile, config))
    return record(session, profile.name, "guard_llm", GUARD_PROMPT_VERSION, "gate0-v1", report)
