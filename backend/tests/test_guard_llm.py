import json

from sdlc_brain.guard import GuardConfig
from sdlc_brain.guard.llm_layer import GROUPS, run_llm_guard
from sdlc_brain.llm import Request
from sdlc_brain.llm.fake import FakeProvider

from .kbfixture import RULE_QUOTE, clean_context


def reply(findings):
    return json.dumps({"findings": findings})


def one(ctx, **over):
    seg = next(s for s in ctx.segments.values() if RULE_QUOTE in s.text)
    base = {
        "criterion": "T03",
        "item": "RULE-0001",
        "message": "Mục thêm điều kiện",
        "quote": RULE_QUOTE,
        "segment_id": seg.id,
        "quote_b": "",
        "segment_b": "",
        "confidence": "high",
        "suggested_fix": "",
    }
    return base | over


def run(ctx, findings, group="T"):
    provider = FakeProvider(lambda r: reply(findings))
    return run_llm_guard(ctx, GuardConfig(), provider, {}, groups=(group,)), provider


def with_ids():
    ctx = clean_context()
    for item in ctx.items:
        if item.key == "r1":
            item.id = "RULE-0001"
    return ctx


def test_verified_quote_keeps_blocker():
    ctx = with_ids()
    (found, _), _ = run(ctx, [one(ctx)])
    assert len(found) == 1
    assert found[0].severity == "blocker" and not found[0].demoted
    assert found[0].method == "llm" and found[0].item == "RULE-0001"


def test_unverifiable_quote_is_demoted_to_warning():
    ctx = with_ids()
    (found, _), _ = run(ctx, [one(ctx, quote="câu này không hề có trong tài liệu gốc")])
    assert found[0].severity == "warning" and found[0].demoted


def test_unknown_segment_is_demoted():
    ctx = with_ids()
    (found, _), _ = run(ctx, [one(ctx, segment_id="S-9999")])
    assert found[0].demoted


def test_contradiction_needs_both_quotes_verified():
    ctx = with_ids()
    seg_b = next(s for s in ctx.segments.values() if "điện thoại" in s.text)
    good = one(
        ctx,
        criterion="K03",
        item="",
        quote_b="Trưởng phòng duyệt được ngay trên điện thoại",
        segment_b=seg_b.id,
    )
    bad = one(
        ctx,
        criterion="K03",
        item="",
        quote_b="đoạn bịa đặt hoàn toàn khác nguồn",
        segment_b=seg_b.id,
    )
    (found, _), _ = run(ctx, [good, bad], group="K")
    assert [f.demoted for f in found] == [False, True]
    assert found[0].evidence["segment_b"] == seg_b.id


def test_criterion_outside_group_and_unknown_dropped():
    ctx = with_ids()
    (found, _), _ = run(ctx, [one(ctx, criterion="R01"), one(ctx, criterion="X99")], group="T")
    assert found == []


def test_unknown_item_id_becomes_none():
    ctx = with_ids()
    (found, _), _ = run(ctx, [one(ctx, item="RULE-9999")])
    assert found[0].item is None


def test_one_call_per_group_and_disabled_skipped():
    ctx = with_ids()
    calls: list[Request] = []

    def responder(request: Request) -> str:
        calls.append(request)
        return reply([])

    cfg = GuardConfig(disabled=set(GROUPS["P"]))
    run_llm_guard(ctx, cfg, FakeProvider(responder), {})
    assert len(calls) == len(GROUPS) - 1
    assert all("<ban_chuan_hoa>" in c.cache_prefix for c in calls)


def test_conflict_with_decided_source_is_warning_not_blocker():
    ctx = with_ids()
    seg = next(s for s in ctx.segments.values() if RULE_QUOTE in s.text)
    other = seg.model_copy(update={"id": "S-8888", "raw": "decision.md"})
    ctx.segments["S-8888"] = other
    ctx.ranks = {seg.raw: 3, "decision.md": 0}
    finding = one(ctx, criterion="K03", quote=RULE_QUOTE, segment_b="S-8888", quote_b=RULE_QUOTE)
    (found, _), _ = run(ctx, [finding], group="K")
    assert found[0].severity == "warning" and not found[0].demoted
    assert found[0].message.startswith("Nguồn cũ lệch quyết định đã chốt")
