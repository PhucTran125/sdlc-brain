from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel

from .findings import FixBy, Severity

DEFAULT_PATH = Path(__file__).with_name("ambiguity_vi.yaml")


class GuardConfig(BaseModel):
    max_rounds: int = 3
    warn_limit_per_feature: int = 10
    max_items_per_mr: int = 30
    max_acceptance_per_feature: int = 10
    severity: dict[str, Severity] = {}
    fix_by: dict[str, FixBy] = {}
    disabled: list[str] = []
    ambiguity_file: str | None = None

    def _ambiguity(self) -> dict[str, list[str]]:
        path = Path(self.ambiguity_file) if self.ambiguity_file else DEFAULT_PATH
        data: dict[str, list[str]] = yaml.safe_load(path.read_text(encoding="utf-8"))
        return data

    def ambiguity_terms(self) -> list[str]:
        return [str(t) for t in self._ambiguity()["terms"]]

    def ambiguity_allowed(self) -> list[str]:
        return [str(t) for t in self._ambiguity().get("allowed") or []]


def load_guard_config(path: str | Path | None) -> GuardConfig:
    if path is None:
        return GuardConfig()
    return GuardConfig.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {})
