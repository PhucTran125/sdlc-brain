"""Guard lớp máy: các quy tắc dạng dữ liệu (mã tiêu chí, hàm kiểm)."""

from __future__ import annotations

from collections.abc import Callable

from ..config import GuardConfig
from ..context import KbContext
from ..criteria import CRITERIA
from ..findings import Finding
from . import quality, schema, source, tests_rules

RuleFn = Callable[[KbContext, GuardConfig], list[Finding]]

RULES: dict[str, RuleFn] = {
    "S01": schema.s01_frontmatter,
    "S02": schema.s02_ids,
    "S03": schema.s03_status,
    "S04": schema.s04_references,
    "S06": schema.s06_paths,
    "S07": schema.s07_dates,
    "T01": source.t01_has_source,
    "T02": source.t02_quotes,
    "T04": source.t04_numbers,
    "T06": source.t06_coverage,
    "T07": source.t07_open_questions,
    "R02": quality.r02_ambiguity,
    "R06": quality.r06_exceptions,
    "R07": quality.r07_effective,
    "R10": quality.r10_feature_size,
    "R11": quality.r11_story,
    "A01": tests_rules.a01_has_acceptance,
    "A02": tests_rules.a02_gwt,
    "A04": quality.a04_concrete,
    "A05": tests_rules.a05_negative,
    "A06": quality.a06_rule_covered,
    "A08": tests_rules.a08_ac_covered,
    "A09": tests_rules.a09_tc_covers,
    "A11": tests_rules.a11_tc_complete,
    "A13": tests_rules.a13_backlog,
    "K01": tests_rules.k01_blocking_questions,
    "K02": tests_rules.k02_question_owner,
    "K08": tests_rules.k08_mr_size,
    "P01": quality.p01_injection,
    "P02": quality.p02_secrets,
}


def apply_policy(finding: Finding, cfg: GuardConfig) -> Finding:
    criterion = CRITERIA[finding.criterion]
    return finding.model_copy(
        update={
            "severity": cfg.severity.get(criterion.id, criterion.severity),
            "fix_by": cfg.fix_by.get(criterion.id, criterion.fix_by),
        }
    )


def run_machine(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    findings: list[Finding] = []
    for criterion_id, rule in RULES.items():
        if criterion_id in cfg.disabled:
            continue
        findings.extend(apply_policy(f, cfg) for f in rule(ctx, cfg))
    for found in findings:
        if found.item and found.feature is None:
            item = next((i for i in ctx.items if i.id == found.item), None)
            if item is not None:
                found.feature = ctx.feature_of(item)
    return findings
