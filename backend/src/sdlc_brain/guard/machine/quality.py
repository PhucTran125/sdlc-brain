from __future__ import annotations

import re

from ...core.models import Actor, Claim, Feature, Rule
from ..config import GuardConfig
from ..context import KbContext, finding
from ..findings import Finding
from ..text_rules import INJECTION, SECRETS, ambiguous_terms


def _ambiguity_targets(ctx: KbContext) -> list[tuple[str, Claim]]:
    targets = [(r.id or r.key, r.statement) for r in ctx.rules]
    for feat in ctx.features:
        targets += [(feat.id or feat.key, c) for ac in feat.acceptance for c in ac.then]
    return targets


def r02_ambiguity(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    terms, allowed = cfg.ambiguity_terms(), cfg.ambiguity_allowed()
    out = []
    for item_id, claim in _ambiguity_targets(ctx):
        found = ambiguous_terms(claim.text, terms, allowed, claim.quote)
        if found:
            out.append(
                finding(
                    "R02",
                    f"từ mơ hồ: {found}",
                    item=item_id,
                    quote=claim.quote,
                    segment_id=claim.segment_id,
                    suggested_fix="thay bằng giá trị đo được hoặc hỏi BA",
                )
            )
    return out


def r06_exceptions(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    return [
        finding("R06", "RULE chưa nêu ngoại lệ hoặc ghi không có ngoại lệ", item=r.id)
        for r in ctx.rules
        if not r.exceptions and not r.no_known_exceptions
    ]


def r07_effective(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    return [
        finding("R07", "RULE chưa có effective_from", item=r.id)
        for r in ctx.rules
        if r.effective_from is None
    ]


def r10_feature_size(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    return [
        finding(
            "R10",
            f"FEAT có {len(f.acceptance)} AC, tối đa {cfg.max_acceptance_per_feature}",
            item=f.id,
        )
        for f in ctx.features
        if len(f.acceptance) > cfg.max_acceptance_per_feature
    ]


def _role_known(feat: Feature, actors: set[str]) -> bool:
    return not actors or feat.role.casefold() in actors


def r11_story(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    actors = {a.title.casefold() for a in ctx.of_type(Actor)}
    out = []
    for feat in (f for f in ctx.features if not f.backlog):
        if not (feat.role.strip() and feat.want.strip() and feat.benefit.strip()):
            out.append(finding("R11", "user story thiếu vai trò, việc hoặc lợi ích", item=feat.id))
        elif not _role_known(feat, actors):
            out.append(finding("R11", f"vai trò {feat.role!r} chưa có mục ACT", item=feat.id))
    return out


def _texts(ctx: KbContext) -> list[tuple[str, str]]:
    return [(i.id or i.key, c.text) for i in ctx.items for c in i.claims()]


def p01_injection(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    return [
        finding("P01", "nội dung chứa chỉ thị nhúng", item=item_id, quote=text[:200])
        for item_id, text in _texts(ctx)
        if INJECTION.search(text)
    ]


def p02_secrets(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    out = []
    for item_id, text in _texts(ctx):
        for name, pattern in SECRETS.items():
            if pattern.search(text):
                out.append(finding("P02", f"nội dung chứa {name}", item=item_id))
    return out


def _rule_ids_by_ac(ctx: KbContext) -> set[str]:
    cited = {r for _, ac in ctx.acceptance() for r in ac.rules}
    return cited | {r for f in ctx.features for r in f.rules}


def a06_rule_covered(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    cited = _rule_ids_by_ac(ctx)
    rules: list[Rule] = ctx.rules
    return [
        finding("A06", "RULE chưa gắn với AC hoặc FEAT nào", item=r.id)
        for r in rules
        if r.id not in cited and r.kind == "business"
    ]


_HAS_DIGIT = re.compile(r"\d")


def a04_concrete(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    return [
        finding("A04", "AC chưa có dữ liệu cụ thể (số hoặc giá trị)", item=ac.id, feature=feat.id)
        for feat, ac in ctx.acceptance()
        if not any(_HAS_DIGIT.search(c.text) for c in [*ac.given, ac.when, *ac.then])
    ]
