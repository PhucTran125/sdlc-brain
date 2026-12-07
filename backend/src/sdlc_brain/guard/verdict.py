from __future__ import annotations

from collections import Counter
from typing import Literal

from .config import GuardConfig
from .findings import Finding

Verdict = Literal["PASS", "PASS_WITH_WARNINGS", "FAIL", "ESCALATED"]


def effective(findings: list[Finding]) -> list[Finding]:
    return [f for f in findings if not f.demoted]


def blockers(findings: list[Finding]) -> list[Finding]:
    return [f for f in effective(findings) if f.severity == "blocker"]


def warnings_per_feature(findings: list[Finding]) -> Counter[str]:
    return Counter(f.feature or "_" for f in findings if f.severity == "warning")


def decide(findings: list[Finding], cfg: GuardConfig, round_no: int = 1) -> Verdict:
    over_limit = any(
        n > cfg.warn_limit_per_feature
        for feature, n in warnings_per_feature(findings).items()
        if feature != "_"
    )
    failing = bool(blockers(findings)) or over_limit
    if failing:
        return "ESCALATED" if round_no >= cfg.max_rounds else "FAIL"
    if any(f.severity == "warning" for f in findings):
        return "PASS_WITH_WARNINGS"
    return "PASS"
