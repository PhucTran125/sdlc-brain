import pytest

from sdlc_brain.evalset.defects import (
    MACHINE,
    ac_without_tc,
    blocking_q,
    fabricated_quote,
    no_effective,
    no_negative,
)
from sdlc_brain.guard import decide, run_machine
from sdlc_brain.guard.findings import Finding
from sdlc_brain.guard.report import ba_markdown, build_report
from sdlc_brain.guard.text_rules import ambiguous_terms

from .kbfixture import CFG, clean_context


def ids(findings):
    return {f.criterion for f in findings}


def test_clean_kb_passes():
    ctx = clean_context()
    findings = run_machine(ctx, CFG)
    assert findings == [] and decide(findings, CFG) == "PASS"


CASES = [(crit, fn, sev) for crit, fn, sev in MACHINE]


@pytest.mark.parametrize(
    ("criterion", "mutate", "severity"), CASES, ids=[m.__name__ for _, m, _ in CASES]
)
def test_defect_is_detected(criterion, mutate, severity):
    findings = run_machine(clean_context(mutate), CFG)
    hit = [f for f in findings if f.criterion == criterion]
    assert hit, f"không bắt được {criterion}; có {ids(findings)}"
    assert hit[0].severity == severity


def test_verdicts():
    blocked = run_machine(clean_context(fabricated_quote), CFG)
    assert decide(blocked, CFG, round_no=1) == "FAIL"
    assert decide(blocked, CFG, round_no=3) == "ESCALATED"
    warned = run_machine(clean_context(no_negative), CFG)
    assert decide(warned, CFG) == "PASS_WITH_WARNINGS"


def test_warning_overflow_per_feature_fails():

    many = [Finding(criterion="A04", severity="warning", message="x", feature="FEAT-0001")] * 11
    assert decide(many, CFG) == "FAIL"
    assert decide(many[:10], CFG) == "PASS_WITH_WARNINGS"


def test_demoted_blocker_does_not_block():

    soft = Finding(criterion="R02", severity="blocker", message="x", demoted=True)
    assert decide([soft], CFG) == "PASS"


def test_fix_by_split_between_extractor_and_ba():
    findings = run_machine(clean_context(blocking_q), CFG)
    assert next(f for f in findings if f.criterion == "K01").fix_by == "ba"
    findings = run_machine(clean_context(ac_without_tc), CFG)
    assert next(f for f in findings if f.criterion == "A08").fix_by == "extractor"


def test_config_can_override_severity_and_disable():
    cfg = CFG.model_copy(update={"severity": {"R07": "blocker"}, "disabled": ["A05"]})
    findings = run_machine(clean_context(lambda i, s: (no_effective(i, s), no_negative(i, s))), cfg)
    assert next(f for f in findings if f.criterion == "R07").severity == "blocker"
    assert "A05" not in ids(findings)


def test_report_shape_and_ba_markdown():
    ctx = clean_context(ac_without_tc)
    findings = run_machine(ctx, CFG)
    verdict = decide(findings, CFG)
    report = build_report(
        ctx,
        findings,
        verdict,
        round_no=1,
        run_id="V-1",
        verifier={"model": "m"},
        target={"raw": ["raw/intake.md"]},
    )
    assert report["verdict"] == "FAIL" and report["summary"]["blockers"] >= 1
    assert report["findings"][0]["id"] == "F-001" and report["metrics"]["ac_with_tc_ratio"] == 0.5
    md = ba_markdown(report, findings)
    assert md.startswith("## Kiểm định Cổng 0: FAIL") and "Lỗi chặn" in md


def test_ambiguity_matches_whole_words_only():

    terms = ["nhanh", "khoảng"]
    assert ambiguous_terms("Phản hồi nhanh", terms) == ["nhanh"]
    assert ambiguous_terms("Chuyển nhanh chóng khoảng 5", terms) == ["nhanh", "khoảng"]
    assert ambiguous_terms("Đơn xử lý nhanhhơn", terms) == []
