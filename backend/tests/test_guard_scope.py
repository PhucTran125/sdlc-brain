from sdlc_brain.core.models import Claim, Feature, Rule
from sdlc_brain.core.render import render_item
from sdlc_brain.extract.repair import plan_targets
from sdlc_brain.guard import run_machine

from .kbfixture import CFG, RULE_QUOTE, clean_context


def criteria(ctx):
    return [f.criterion for f in run_machine(ctx, CFG)]


def claim(ctx, sid):
    return Claim(text=RULE_QUOTE, segment_id=sid, quote=RULE_QUOTE, match="exact")


def seg_id(ctx):
    return next(s.id for s in ctx.segments.values() if RULE_QUOTE in s.text)


def add_rule(ctx, kind):
    sid = seg_id(ctx)
    rule = Rule(
        key="rt", id="RULE-0099", title="Quy ước kỹ thuật", statement=claim(ctx, sid), kind=kind
    )
    ctx.items.append(rule)
    return rule


def test_technical_rule_needs_no_acceptance():
    ctx = clean_context()
    add_rule(ctx, "technical")
    assert "A06" not in criteria(ctx)


def test_business_rule_without_a_feature_is_reported_but_never_blocks():
    ctx = clean_context()
    rule = add_rule(ctx, "business")
    found = [f for f in run_machine(ctx, CFG) if f.criterion == "A06"]
    assert [(f.item, f.severity, f.fix_by) for f in found] == [(rule.id, "warning", "ba")]
    assert plan_targets(ctx.items, found) == {}


def feature(ctx, backlog, acceptance=None):
    sid = seg_id(ctx)
    feat = Feature(
        key="fb",
        id="FEAT-0099",
        title="Xuất Excel",
        role="",
        want="",
        benefit="",
        story_claim=claim(ctx, sid),
        backlog=backlog,
        acceptance=acceptance or [],
    )
    ctx.items.append(feat)
    return feat


def test_backlog_feature_is_not_blocked_and_reported_once():
    ctx = clean_context()
    feature(ctx, True)
    feature(ctx, True).id = "FEAT-0098"
    found = run_machine(ctx, CFG)
    codes = [f.criterion for f in found]
    assert "A01" not in codes and "R11" not in codes
    assert codes.count("A13") == 1 and "2 FEAT" in next(
        f.message for f in found if f.criterion == "A13"
    )
    assert all(f.severity != "blocker" for f in found if f.criterion == "A13")


def test_feature_without_backlog_flag_still_blocked():
    ctx = clean_context()
    feature(ctx, False)
    assert "A01" in criteria(ctx)


def test_backlog_feature_renders_marker():
    ctx = clean_context()
    feat = feature(ctx, True)
    text = render_item(feat, ctx.segments)
    assert "backlog: true" in text and "Chưa có tiêu chí chấp nhận" in text
