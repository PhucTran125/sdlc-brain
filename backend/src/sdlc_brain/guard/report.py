from __future__ import annotations

from typing import Any

from .context import KbContext
from .findings import Finding
from .verdict import Verdict, blockers, warnings_per_feature

REPORT_VERSION = "1.0"
RULESET = "gate0-v1"


def metrics(ctx: KbContext) -> dict[str, float | int]:
    acs = [ac for _, ac in ctx.acceptance()]
    covered = {c for t in ctx.tests for c in t.covers}
    claims = [c for i in ctx.items for c in i.claims()]
    verified = [c for c in claims if c.verified]
    return {
        "ac_with_tc_ratio": round(sum(1 for a in acs if a.id in covered) / len(acs), 3)
        if acs
        else 1.0,
        "quotes_verified_ratio": round(len(verified) / len(claims), 3) if claims else 1.0,
        "open_blocking_q": sum(1 for q in ctx.questions if q.blocking and q.state == "open"),
    }


def build_report(
    ctx: KbContext,
    findings: list[Finding],
    verdict: Verdict,
    *,
    round_no: int,
    run_id: str,
    verifier: dict[str, Any],
    target: dict[str, Any],
) -> dict[str, Any]:
    numbered = [
        {"id": f"F-{n:03d}", **f.model_dump(exclude_none=True)} for n, f in enumerate(findings, 1)
    ]
    return {
        "report_version": REPORT_VERSION,
        "run_id": run_id,
        "verifier": {**verifier, "ruleset": RULESET},
        "target": target,
        "round": round_no,
        "verdict": verdict,
        "summary": {
            "blockers": len(blockers(findings)),
            "warnings": sum(1 for f in findings if f.severity == "warning" or f.demoted),
            "items_checked": len(ctx.items),
        },
        "metrics": metrics(ctx),
        "findings": numbered,
    }


def _table(rows: list[Finding]) -> str:
    lines = ["| Tiêu chí | Mục | Vấn đề | Gợi ý |", "|---|---|---|---|"]
    for f in rows:
        label = f"{f.message} (chưa xác minh)" if f.demoted else f.message
        where = f.item or f.segment_id or ""
        lines.append(f"| {f.criterion} | {where} | {label} | {f.suggested_fix or ''} |")
    return "\n".join(lines)


def ba_markdown(report: dict[str, Any], findings: list[Finding]) -> str:
    summary = report["summary"]
    head = (
        f"## Kiểm định Cổng 0: {report['verdict']}\n"
        f"Vòng {report['round']} · ruleset {report['verifier']['ruleset']} · "
        f"{summary['items_checked']} mục · {summary['blockers']} blocker · "
        f"{summary['warnings']} cảnh báo\n"
    )
    met = report["metrics"]
    table = (
        "\n| Chỉ số | Giá trị |\n|---|---|\n"
        f"| AC có TC | {met['ac_with_tc_ratio']} |\n"
        f"| Trích dẫn đã xác minh | {met['quotes_verified_ratio']} |\n"
        f"| Q chặn đang mở | {met['open_blocking_q']} |\n"
    )
    asks = [f for f in findings if f.fix_by == "ba" and f.severity == "blocker"]
    parts = [head, table]
    if asks:
        parts.append(
            "\n### BA cần quyết định\n"
            + "\n".join(f"- {a.item or a.segment_id}: {a.message}" for a in asks)
        )
    warns = [f for f in findings if f.severity == "warning" or f.demoted]
    if warns:
        parts.append(f"\n### Cảnh báo ({len(warns)})\n" + _table(warns))
    blk = blockers(findings)
    if blk:
        parts.append(f"\n### Lỗi chặn ({len(blk)})\n" + _table(blk))
    over = {k: v for k, v in warnings_per_feature(findings).items() if k != "_"}
    if over:
        parts.append("\nCảnh báo theo feature: " + ", ".join(f"{k}={v}" for k, v in over.items()))
    return "\n".join(parts) + "\n"
