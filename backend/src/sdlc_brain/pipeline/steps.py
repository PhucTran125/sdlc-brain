"""Các bước của một lượt chạy: trích xuất hoặc sửa, gán id, guard hai lớp, báo cáo, vòng sửa."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from ..core.ids import IdAllocator
from ..core.models import Item, Question, assign_ids, pin_keys
from ..core.render import item_path, render_item
from ..core.segment import Segment
from ..extract import ExtractionOutcome, Extractor
from ..extract.repair import Answer
from ..guard import GuardConfig, KbContext, decide, run_machine
from ..guard.findings import Finding
from ..guard.llm_layer import run_llm_guard
from ..guard.report import ba_markdown, build_report
from ..guard.verdict import Verdict
from ..llm import LLMProvider, Usage


@dataclass
class Previous:
    items: list[Item]
    findings: list[Finding]
    round_no: int


@dataclass
class RunResult(Previous):
    outcome: ExtractionOutcome
    verdict: Verdict
    report: dict[str, Any]
    ba_report: str
    files: dict[str, str]
    guard_usage: Usage = field(default_factory=Usage)


@dataclass
class Inputs:
    segments: list[Segment]
    ranks: dict[str, int]
    extractor: Extractor
    cfg: GuardConfig
    guard_llm: LLMProvider | None = None
    existing_ids: set[str] = field(default_factory=set)
    run_id: str = "local"
    raws: list[str] | None = None
    shadow_llm: bool = False


def _guard(ctx: KbContext, inputs: Inputs) -> tuple[list[Finding], Usage]:
    findings = run_machine(ctx, inputs.cfg)
    fixable_by_extractor = any(
        f.severity == "blocker" and f.fix_by == "extractor" for f in findings
    )
    if inputs.guard_llm is None or fixable_by_extractor:
        return findings, Usage()
    found, usage = run_llm_guard(ctx, inputs.cfg, inputs.guard_llm, inputs.ranks)
    if inputs.shadow_llm:
        found = [f.model_copy(update={"severity": "warning", "demoted": True}) for f in found]
    return [*findings, *found], usage


def blocker_signature(findings: list[Finding]) -> frozenset[tuple[str, str | None]]:
    return frozenset((f.criterion, f.item) for f in findings if f.severity == "blocker")


def evaluate(
    items: list[Item],
    outcome: ExtractionOutcome,
    inputs: Inputs,
    round_no: int,
    previous: frozenset[tuple[str, str | None]] | None = None,
) -> RunResult:
    taken = inputs.existing_ids | {i.id for i in items if i.id}
    assign_ids(items, IdAllocator(taken))
    by_id = {s.id: s for s in inputs.segments}
    ctx = KbContext(
        items=items, segments=by_id, existing_ids=inputs.existing_ids, ranks=inputs.ranks
    )
    findings, guard_usage = _guard(ctx, inputs)
    stalled = previous is not None and blocker_signature(findings) == previous
    verdict = decide(findings, inputs.cfg, inputs.cfg.max_rounds if stalled else round_no)
    verifier = inputs.guard_llm or inputs.extractor.provider
    report = build_report(
        ctx,
        findings,
        verdict,
        round_no=round_no,
        run_id=inputs.run_id,
        verifier={"model": verifier.profile.model},
        target={"raw": inputs.raws or sorted(inputs.ranks)},
    )
    files = {item_path(i): render_item(i, by_id) for i in items if i.id}
    return RunResult(
        items=items,
        findings=findings,
        round_no=round_no,
        outcome=outcome,
        verdict=verdict,
        report=report,
        ba_report=ba_markdown(report, findings),
        files=files,
        guard_usage=guard_usage,
    )


def first_round(inputs: Inputs) -> RunResult:
    outcome = inputs.extractor.run(inputs.segments, inputs.ranks)
    return evaluate(outcome.items, outcome, inputs, 1)


def _mark_answered(items: list[Item], answers: list[Answer]) -> None:
    answered = {a.question_id for a in answers}
    for item in items:
        if isinstance(item, Question) and item.id in answered:
            item.state = "answered"
            item.blocking = False


def next_round(prev: Previous, inputs: Inputs, answers: list[Answer] | None = None) -> RunResult:
    answers = answers or []
    pin_keys(prev.items)
    outcome = inputs.extractor.repair(
        prev.items, inputs.segments, inputs.ranks, prev.findings, answers
    )
    _mark_answered(outcome.items, answers)
    signature = None if answers else blocker_signature(prev.findings)
    return evaluate(outcome.items, outcome, inputs, prev.round_no + 1, signature)


def needs_ba(result: RunResult) -> bool:
    return any(f.severity == "blocker" and f.fix_by == "ba" for f in result.findings)


def can_self_repair(result: RunResult) -> bool:
    if result.verdict != "FAIL":
        return False
    return any(f.severity == "blocker" and f.fix_by == "extractor" for f in result.findings)


def run_rounds(
    inputs: Inputs,
    previous: Previous | None = None,
    answers: list[Answer] | None = None,
    on_round: Callable[[RunResult], None] | None = None,
) -> RunResult:
    result = next_round(previous, inputs, answers) if previous else first_round(inputs)
    if on_round:
        on_round(result)
    while can_self_repair(result):
        result = next_round(result, inputs)
        if on_round:
            on_round(result)
    return result


def run_pipeline(
    segments: list[Segment],
    ranks: dict[str, int],
    extractor: Extractor,
    cfg: GuardConfig,
    *,
    guard_llm: LLMProvider | None = None,
    existing_ids: set[str] | None = None,
    run_id: str = "local",
    raws: list[str] | None = None,
) -> RunResult:
    inputs = Inputs(segments, ranks, extractor, cfg, guard_llm, existing_ids or set(), run_id, raws)
    return run_rounds(inputs)
