import json

from sdlc_brain.evalset import evaluate, markdown
from sdlc_brain.evalset.base import RULE_QUOTE, clean_context
from sdlc_brain.evalset.defects import LLM, all_defects
from sdlc_brain.guard import GuardConfig
from sdlc_brain.llm import Request
from sdlc_brain.llm.fake import FakeProvider

CFG = GuardConfig()
CONFLICT = "Đơn trên 5 triệu thì nhân viên bán hàng được tự duyệt, không cần trưởng phòng"


def rule_segment():
    ctx = clean_context()
    return next(s.id for s in ctx.segments.values() if RULE_QUOTE in s.text)


def finding(criterion, quote=RULE_QUOTE, segment="", **extra):
    return {
        "criterion": criterion,
        "item": "",
        "message": f"phát hiện {criterion}",
        "quote": quote,
        "segment_id": segment or rule_segment(),
        "quote_b": "",
        "segment_b": "",
        "confidence": "high",
        "suggested_fix": "",
    } | extra


def oracle(request: Request) -> str:
    out = []
    for criteria, _, marker, _ in LLM:
        criterion = criteria[0]
        if marker in request.cache_prefix and criterion in request.user:
            extra = {"quote_b": CONFLICT, "segment_b": "S-8001"} if criterion == "K03" else {}
            out.append(finding(criterion, **extra))
    return json.dumps({"findings": out})


def test_machine_only_report_is_honest_and_complete():
    report = evaluate(CFG)
    summary = report.summary()
    assert summary["recall_blocker"]["machine"] == 1.0
    assert summary["false_alarm_rate"]["machine"] == 0.0
    assert summary["recall_blocker"]["llm"] is None and not summary["measured_by_model"]
    text = markdown(report)
    assert "chưa đo" in text and "KHÔNG phải số đo chất lượng model" in text


def test_every_machine_warning_defect_is_also_detected():
    report = evaluate(CFG)
    machine = [c for c in report.cases if c.layer == "machine"]
    assert len(machine) == len([d for d in all_defects() if d.layer == "machine"])
    assert all(c.detected for c in machine)


def test_oracle_guard_gets_full_recall_but_is_not_a_model_measurement():
    report = evaluate(CFG, FakeProvider(oracle))
    summary = report.summary()
    assert summary["recall_blocker"]["llm"] == 1.0
    assert summary["false_alarm_rate"]["llm"] == 0.0
    assert not summary["measured_by_model"]
    assert report.usage.input_tokens > 0


def test_lazy_guard_has_zero_recall():
    report = evaluate(CFG, FakeProvider(lambda r: json.dumps({"findings": []})))
    assert report.recall("llm") == 0.0
    assert set(report.missed()) == {fn.__name__ for _, fn, _, _ in LLM}


def test_noisy_guard_with_real_quotes_raises_false_alarms():
    noisy = FakeProvider(lambda r: json.dumps({"findings": [finding("T03")]}))
    report = evaluate(CFG, noisy)
    assert report.false_alarm_rate("llm") == 1.0


def test_hallucinated_findings_are_demoted_and_do_not_count_as_false_alarms():
    lying = FakeProvider(
        lambda r: json.dumps({"findings": [finding("T03", quote="câu bịa không có trong nguồn")]})
    )
    report = evaluate(CFG, lying)
    assert report.false_alarm_rate("llm") == 0.0
    assert report.recall("llm") == 0.0
