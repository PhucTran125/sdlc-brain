"""Các bước thuần của một lượt chạy: trích xuất, gán id, guard, báo cáo."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..core.ids import IdAllocator
from ..core.models import Item, assign_ids
from ..core.render import item_path, render_item
from ..core.segment import Segment
from ..extract import ExtractionOutcome, Extractor
from ..guard import GuardConfig, KbContext, decide, run_machine
from ..guard.findings import Finding
from ..guard.report import ba_markdown, build_report
from ..guard.verdict import Verdict


@dataclass
class RunResult:
    items: list[Item]
    outcome: ExtractionOutcome
    findings: list[Finding]
    verdict: Verdict
    report: dict[str, Any]
    ba_report: str
    files: dict[str, str]


def run_pipeline(
    segments: list[Segment],
    ranks: dict[str, int],
    extractor: Extractor,
    cfg: GuardConfig,
    *,
    existing_ids: set[str] | None = None,
    round_no: int = 1,
    run_id: str = "local",
    raws: list[str] | None = None,
) -> RunResult:
    outcome = extractor.run(segments, ranks)
    items = outcome.items
    assign_ids(items, IdAllocator(existing_ids or ()))
    by_id = {s.id: s for s in segments}
    ctx = KbContext(items=items, segments=by_id, existing_ids=existing_ids or set(), ranks=ranks)
    findings = run_machine(ctx, cfg)
    verdict = decide(findings, cfg, round_no)
    report = build_report(
        ctx,
        findings,
        verdict,
        round_no=round_no,
        run_id=run_id,
        verifier={"model": extractor.provider.profile.model},
        target={"raw": raws or sorted(ranks)},
    )
    files = {item_path(i): render_item(i, by_id) for i in items if i.id}
    return RunResult(
        items, outcome, findings, verdict, report, ba_markdown(report, findings), files
    )
