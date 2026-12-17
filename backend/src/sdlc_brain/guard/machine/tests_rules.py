from __future__ import annotations

from ..config import GuardConfig
from ..context import KbContext, finding
from ..findings import Finding


def a01_has_acceptance(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    return [
        finding("A01", "FEAT chưa có AC nào", item=f.id, feature=f.id)
        for f in ctx.features
        if not f.acceptance and not f.backlog
    ]


def a13_backlog(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    count = sum(1 for f in ctx.features if f.backlog and not f.acceptance)
    if not count:
        return []
    return [finding("A13", f"{count} FEAT ở backlog, chưa có AC; cần PTYC chi tiết để viết AC")]


def a02_gwt(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    return [
        finding("A02", "AC thiếu Given hoặc Then", item=ac.id, feature=feat.id)
        for feat, ac in ctx.acceptance()
        if not ac.given or not ac.then
    ]


def a05_negative(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    return [
        finding(
            "A05", "FEAT chưa có AC âm (lỗi, thiếu quyền, dữ liệu sai)", item=f.id, feature=f.id
        )
        for f in ctx.features
        if f.acceptance and not any(ac.negative for ac in f.acceptance)
    ]


def a08_ac_covered(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    covered = {c for t in ctx.tests for c in t.covers}
    return [
        finding(
            "A08",
            "AC chưa có TC nào covers",
            item=ac.id,
            feature=feat.id,
            suggested_fix=f"Thêm TC với covers: [{ac.id}]",
        )
        for feat, ac in ctx.acceptance()
        if ac.id not in covered
    ]


def a09_tc_covers(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    ac_ids = {ac.id for _, ac in ctx.acceptance()} | ctx.existing_ids
    out = []
    for tc in ctx.tests:
        if not tc.covers:
            out.append(finding("A09", "TC mồ côi: covers rỗng", item=tc.id))
        out.extend(
            finding("A09", f"covers trỏ tới AC không có: {c}", item=tc.id)
            for c in tc.covers
            if c not in ac_ids
        )
    return out


def a11_tc_complete(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    out = []
    for tc in ctx.tests:
        missing = [
            n
            for n, v in (
                ("điều kiện đầu", tc.preconditions),
                ("bước", tc.steps),
                ("kết quả", tc.expected),
            )
            if not v
        ]
        if missing:
            out.append(
                finding("A11", f"TC thiếu {missing}", item=tc.id, feature=ctx.feature_of(tc))
            )
    return out


def k01_blocking_questions(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    return [
        finding(
            "K01",
            "còn câu hỏi chặn chưa trả lời",
            item=q.id,
            quote=q.question.quote,
            segment_id=q.question.segment_id,
            evidence={"question": q.question.text, "blocks": q.blocks},
        )
        for q in ctx.questions
        if q.blocking and q.state == "open"
    ]


def k02_question_owner(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    return [
        finding("K02", "Q chặn chưa có người trả lời (asked_to)", item=q.id)
        for q in ctx.questions
        if q.blocking and not q.asked_to
    ]


def k08_mr_size(ctx: KbContext, cfg: GuardConfig) -> list[Finding]:
    if len(ctx.items) <= cfg.max_items_per_mr:
        return []
    return [finding("K08", f"MR có {len(ctx.items)} mục, tối đa {cfg.max_items_per_mr}; nên tách")]
