from sdlc_brain.evalset import scorecard, scorecard_json, scorecard_markdown

from .kbfixture import CFG, clean_context


def metrics():
    ctx = clean_context()
    return {m.id: m for m in scorecard(ctx.items, ctx.segments, CFG)}


def test_clean_kb_meets_traceability_and_test_standards():
    m = metrics()
    assert m["TR1"].ratio == 1.0
    assert m["TC1"].ok and m["TC2"].ok and m["US4"].ok


def test_metrics_without_subject_have_no_verdict():
    ctx = clean_context(lambda items, segs: items.clear())
    out = {m.id: m for m in scorecard(ctx.items, ctx.segments, CFG)}
    assert out["US1"].ok is None and out["TC3"].ok is None


def test_markdown_and_json_cover_every_metric():
    ctx = clean_context()
    found = scorecard(ctx.items, ctx.segments, CFG)
    text = scorecard_markdown(found)
    assert all(m.id in text for m in found) and "Đạt " in text
    assert len(scorecard_json(found)) == len(found)
