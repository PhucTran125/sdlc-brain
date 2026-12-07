import pytest

from sdlc_brain.core.ids import IdAllocator
from sdlc_brain.core.models import (
    AcceptanceCriterion,
    Claim,
    Feature,
    Question,
    Rule,
    TestCase,
    assign_ids,
    verify_claims,
)
from sdlc_brain.core.render import item_path, parse_frontmatter, render_item
from sdlc_brain.core.segment import segment_text

RAW = """# Quy tắc

- [R] Đơn trên 5 triệu thì phải trưởng phòng duyệt
- [?] "trên 5 triệu" tính trước hay sau thuế?
- Trưởng phòng duyệt được ngay trên điện thoại
"""


@pytest.fixture
def segs():
    return {s.id: s for s in segment_text("raw/intake.md", RAW)}


def sid(segs, needle):
    return next(i for i, s in segs.items() if needle in s.text)


def build(segs):
    rule = Rule(
        key="r1",
        title="Đơn trên 5 triệu cần trưởng phòng duyệt",
        statement=Claim(
            text="Đơn trên 5 triệu phải được trưởng phòng duyệt.",
            segment_id=sid(segs, "[R]"),
            quote="Đơn trên 5 triệu thì phải trưởng phòng duyệt",
        ),
        no_known_exceptions=True,
        effective_from="2026-01-01",
        open_questions=["q1"],
        related=["f1"],
    )
    q = Question(
        key="q1",
        title="Ngưỡng 5 triệu tính trước hay sau thuế?",
        question=Claim(
            text="Ngưỡng 5 triệu tính trước hay sau thuế?",
            segment_id=sid(segs, "[?]"),
            quote="tính trước hay sau thuế",
        ),
        blocking=False,
        blocks=["r1"],
    )
    feat = Feature(
        key="f1",
        title="Duyệt đơn giá trị cao",
        role="trưởng phòng",
        want="duyệt đơn chờ duyệt",
        benefit="đơn lớn không bị chậm",
        story_claim=Claim(
            text="Trưởng phòng duyệt trên điện thoại",
            segment_id=sid(segs, "điện thoại"),
            quote="Trưởng phòng duyệt được ngay trên điện thoại",
        ),
        rules=["r1"],
        acceptance=[
            AcceptanceCriterion(
                title="Duyệt thành công",
                rules=["r1"],
                given=[
                    Claim(
                        text="Đơn DH-100 5.200.000 đ chờ duyệt",
                        segment_id=sid(segs, "[R]"),
                        quote="Đơn trên 5 triệu thì phải trưởng phòng duyệt",
                    )
                ],
                when=Claim(
                    text="Trưởng phòng bấm Duyệt",
                    segment_id=sid(segs, "điện thoại"),
                    quote="Trưởng phòng duyệt được ngay",
                ),
                then=[
                    Claim(
                        text="Đơn chuyển Đã duyệt",
                        segment_id=sid(segs, "điện thoại"),
                        quote="duyệt được ngay trên điện thoại",
                    )
                ],
            )
        ],
    )
    tc = TestCase(
        key="t1",
        title="Duyệt đơn 5.200.000 đ",
        covers=["f1#1"],
        preconditions=["Có TP01"],
        steps=["Đăng nhập", "Bấm Duyệt"],
        expected=["Trạng thái = Đã duyệt"],
        data={"order_total": "5200000"},
    )
    return [rule, q, feat, tc]


def test_verify_and_assign_ids(segs):
    items = build(segs)
    res = verify_claims(items, segs)
    assert all(r.verified for r in res)
    unresolved = assign_ids(items, IdAllocator())
    assert unresolved == []
    rule, q, feat, tc = items
    assert (rule.id, q.id, feat.id, tc.id) == ("RULE-0001", "Q-0001", "FEAT-0001", "TC-0001")
    assert rule.open_questions == ["Q-0001"] and rule.related == ["FEAT-0001"]
    assert feat.acceptance[0].id == "AC-FEAT-0001-1"
    assert feat.acceptance[0].rules == ["RULE-0001"]
    assert tc.covers == ["AC-FEAT-0001-1"]


def test_unresolved_reference_reported(segs):
    items = build(segs)
    items[0].related = ["khong-ton-tai"]
    assert assign_ids(items, IdAllocator()) == ["khong-ton-tai"]


def test_fabricated_claim_marked_none(segs):
    items = build(segs)
    items[0].statement.quote = "đơn khách hợp đồng khung không cần duyệt"
    verify_claims(items, segs)
    assert items[0].statement.match == "none" and not items[0].statement.verified


def test_wrong_segment_id_marked_none(segs):
    items = build(segs)
    items[0].statement.segment_id = "S-9999"
    verify_claims(items, segs)
    assert items[0].statement.match == "none"


def test_render_frontmatter_roundtrip_and_body(segs):
    items = build(segs)
    verify_claims(items, segs)
    assign_ids(items, IdAllocator())
    rule = items[0]
    text = render_item(rule, segs)
    fm, body = parse_frontmatter(text)
    assert fm["id"] == "RULE-0001" and fm["type"] == "RULE" and fm["status"] == "draft"
    assert fm["effective_from"] == "2026-01-01"
    assert fm["source"][0]["quote"] == "Đơn trên 5 triệu thì phải trưởng phòng duyệt"
    assert fm["source"][0]["match"] == "exact"
    assert "## Phát biểu" in body and "Không có ngoại lệ đã biết." in body
    assert item_path(rule) == "kb/rules/RULE-0001.md"


def test_render_all_types(segs):
    items = build(segs)
    verify_claims(items, segs)
    assign_ids(items, IdAllocator())
    for it in items:
        fm, body = parse_frontmatter(render_item(it, segs))
        assert fm["id"] == it.id and body.strip()
    feat_text = render_item(items[2], segs)
    assert "### AC-FEAT-0001-1: Duyệt thành công" in feat_text
    assert "**Given**" in feat_text and "**When**" in feat_text and "**Then**" in feat_text
    tc_fm, _ = parse_frontmatter(render_item(items[3], segs))
    assert tc_fm["covers"] == ["AC-FEAT-0001-1"]


def test_parse_frontmatter_errors():
    with pytest.raises(ValueError):
        parse_frontmatter("không có frontmatter")
