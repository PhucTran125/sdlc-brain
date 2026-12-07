"""Đo guard trên bộ lỗi cài sẵn: recall lỗi chặn, báo động giả trên KB sạch, báo cáo theo model."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from ..guard import GuardConfig, run_machine
from ..guard.findings import Finding
from ..guard.llm_layer import run_llm_guard
from ..llm import LLMProvider, Usage
from ..llm.budget import cost_of
from .base import clean_context
from .defects import CLEAN, Defect, all_defects

RANKS = {"raw/intake.md": 3, "raw/kien-truc.md": 3}


@dataclass
class CaseResult:
    name: str
    layer: str
    expect: list[str]
    found: list[str]
    detected: bool
    skipped: bool = False


@dataclass
class CleanResult:
    name: str
    layer: str
    blockers: list[str]
    skipped: bool = False


@dataclass
class EvalReport:
    model: str
    measured_by_model: bool
    cases: list[CaseResult] = field(default_factory=list)
    clean: list[CleanResult] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    cost_usd: float = 0.0

    def recall(self, layer: str, severity: str = "blocker") -> float | None:
        rows = [c for c in self.cases if c.layer == layer and not c.skipped]
        rows = [c for c in rows if c.name in BLOCKERS] if severity == "blocker" else rows
        return sum(c.detected for c in rows) / len(rows) if rows else None

    def false_alarm_rate(self, layer: str) -> float | None:
        rows = [c for c in self.clean if c.layer == layer and not c.skipped]
        return sum(bool(c.blockers) for c in rows) / len(rows) if rows else None

    def missed(self) -> list[str]:
        return [c.name for c in self.cases if not c.skipped and not c.detected]

    def summary(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "measured_by_model": self.measured_by_model,
            "recall_blocker": {k: self.recall(k) for k in ("machine", "llm")},
            "false_alarm_rate": {k: self.false_alarm_rate(k) for k in ("machine", "llm")},
            "missed": self.missed(),
            "tokens": self.usage.model_dump(),
            "cost_usd": round(self.cost_usd, 4),
            "cases": [asdict(c) for c in self.cases],
            "clean": [asdict(c) for c in self.clean],
        }


BLOCKERS = {d.name for d in all_defects() if d.severity == "blocker"}


def _hit(defect: Defect, findings: list[Finding]) -> list[Finding]:
    hits = [f for f in findings if f.criterion in defect.expect and not f.demoted]
    if defect.severity == "blocker":
        return [f for f in hits if f.severity == "blocker"]
    return hits


def evaluate(cfg: GuardConfig, guard_llm: LLMProvider | None = None) -> EvalReport:
    model = guard_llm.profile.model if guard_llm else "máy (không dùng LLM)"
    measured = guard_llm is not None and guard_llm.profile.adapter != "fake"
    report = EvalReport(model=model, measured_by_model=measured)
    for defect in all_defects():
        if defect.layer == "llm" and guard_llm is None:
            report.cases.append(
                CaseResult(defect.name, "llm", list(defect.expect), [], False, skipped=True)
            )
            continue
        ctx = clean_context(defect.mutate)
        findings = run_machine(ctx, cfg)
        if defect.layer == "llm" and guard_llm is not None:
            extra, usage = run_llm_guard(ctx, cfg, guard_llm, RANKS)
            findings += extra
            report.usage = report.usage + usage
        hits = _hit(defect, findings)
        report.cases.append(
            CaseResult(
                defect.name,
                defect.layer,
                list(defect.expect),
                sorted({f.criterion for f in hits}),
                bool(hits),
            )
        )
    for mutate in CLEAN:
        ctx = clean_context(mutate)
        machine = [f for f in run_machine(ctx, cfg) if f.severity == "blocker" and not f.demoted]
        report.clean.append(CleanResult(mutate.__name__, "machine", [f.criterion for f in machine]))
        if guard_llm is None:
            report.clean.append(CleanResult(mutate.__name__, "llm", [], skipped=True))
            continue
        found, usage = run_llm_guard(ctx, cfg, guard_llm, RANKS)
        report.usage = report.usage + usage
        blocking = [f.criterion for f in found if f.severity == "blocker" and not f.demoted]
        report.clean.append(CleanResult(mutate.__name__, "llm", blocking))
    if guard_llm is not None:
        report.cost_usd = cost_of(report.usage, guard_llm.profile.pricing)
    return report


def markdown(report: EvalReport) -> str:
    s = report.summary()

    def pct(value: float | None) -> str:
        return "chưa đo" if value is None else f"{value:.0%}"

    note = (
        "Số liệu đo bằng model thật."
        if report.measured_by_model
        else "KHÔNG phải số đo chất lượng model: provider giả hoặc chỉ chạy lớp máy."
    )
    recall, alarm = s["recall_blocker"], s["false_alarm_rate"]
    lines = [
        f"## Đánh giá guard: {s['model']}",
        "",
        note,
        "",
        "| Lớp | Recall lỗi chặn | Báo động giả trên KB sạch |",
        "|---|---|---|",
        f"| Máy | {pct(recall['machine'])} | {pct(alarm['machine'])} |",
        f"| LLM | {pct(recall['llm'])} | {pct(alarm['llm'])} |",
        "",
        f"Bỏ sót: {', '.join(s['missed']) or 'không'}",
        f"Token vào/ra: {report.usage.input_tokens}/{report.usage.output_tokens}, "
        f"chi phí ước tính: {s['cost_usd']} USD",
    ]
    return "\n".join(lines) + "\n"
