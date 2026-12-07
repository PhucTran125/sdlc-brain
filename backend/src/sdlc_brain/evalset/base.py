"""Bản KB sạch dùng làm nền cho bộ lỗi cài sẵn và test."""

from collections.abc import Callable

from ..core.ids import IdAllocator
from ..core.models import (
    AcceptanceCriterion,
    Actor,
    Claim,
    Feature,
    Item,
    Question,
    Rule,
    TestCase,
    assign_ids,
    verify_claims,
)
from ..core.segment import Segment, segment_text
from ..guard import GuardConfig, KbContext

Mutate = Callable[[list[Item], dict[str, Segment]], None]

RAW = """# Duyệt đơn

- [R] Đơn trên 5 triệu thì phải trưởng phòng duyệt
- [?] Ngưỡng 5 triệu tính trước hay sau thuế?
- Trưởng phòng duyệt được ngay trên điện thoại
- Nhân viên bán hàng là người tạo đơn hàng
- Nhân viên bán hàng không được tự duyệt đơn của mình
"""

RULE_QUOTE = "Đơn trên 5 triệu thì phải trưởng phòng duyệt"
PHONE_QUOTE = "Trưởng phòng duyệt được ngay trên điện thoại"
DENY_QUOTE = "Nhân viên bán hàng không được tự duyệt đơn của mình"


def segments() -> dict[str, Segment]:
    return {s.id: s for s in segment_text("raw/intake.md", RAW)}


def cl(segs: dict[str, Segment], needle: str, quote: str, text: str | None = None) -> Claim:
    sid = next(i for i, s in segs.items() if needle in s.text)
    return Claim(text=text or quote, segment_id=sid, quote=quote)


def build_items(segs: dict[str, Segment]) -> list[Item]:
    actor = Actor(
        key="a1",
        title="trưởng phòng",
        description=cl(segs, "điện thoại", PHONE_QUOTE, "Trưởng phòng duyệt đơn"),
    )
    rule = Rule(
        key="r1",
        title="Đơn trên 5 triệu cần trưởng phòng duyệt",
        statement=cl(segs, "[R]", RULE_QUOTE, "Đơn trên 5 triệu phải được trưởng phòng duyệt."),
        no_known_exceptions=True,
        effective_from="2026-01-01",
    )
    question = Question(
        key="q1",
        title="Ngưỡng 5 triệu tính trước hay sau thuế",
        question=cl(segs, "[?]", "Ngưỡng 5 triệu tính trước hay sau thuế?"),
        blocking=False,
        asked_to="kế toán",
        blocks=["r1"],
    )
    feat = Feature(
        key="f1",
        title="Duyệt đơn giá trị cao",
        role="trưởng phòng",
        want="duyệt đơn chờ duyệt",
        benefit="đơn lớn không bị chậm",
        story_claim=cl(segs, "điện thoại", PHONE_QUOTE),
        rules=["r1"],
        acceptance=[
            AcceptanceCriterion(
                title="Duyệt thành công",
                rules=["r1"],
                given=[cl(segs, "[R]", RULE_QUOTE, "Đơn trên 5 triệu đang chờ duyệt")],
                when=cl(
                    segs, "điện thoại", "Trưởng phòng duyệt được ngay", "Trưởng phòng bấm Duyệt"
                ),
                then=[
                    cl(segs, "điện thoại", "duyệt được ngay trên điện thoại", "Đơn chuyển Đã duyệt")
                ],
            ),
            AcceptanceCriterion(
                title="Nhân viên không tự duyệt được",
                rules=["r1"],
                negative=True,
                given=[cl(segs, "[R]", RULE_QUOTE, "Đơn trên 5 triệu của nhân viên")],
                when=cl(
                    segs, "không được tự duyệt", DENY_QUOTE, "Nhân viên bấm Duyệt đơn của mình"
                ),
                then=[
                    cl(
                        segs,
                        "không được tự duyệt",
                        DENY_QUOTE,
                        "Hệ thống từ chối và trạng thái không đổi",
                    )
                ],
            ),
        ],
    )
    tests = [
        TestCase(
            key=f"t{n}",
            title=f"Kiểm AC {n}",
            covers=[f"f1#{n}"],
            preconditions=["Có tài khoản"],
            steps=["Bấm Duyệt"],
            expected=["Đúng như AC"],
        )
        for n in (1, 2)
    ]
    return [actor, rule, question, feat, *tests]


def clean_context(mutate: Mutate | None = None) -> KbContext:
    segs = segments()
    items = build_items(segs)
    if mutate:
        mutate(items, segs)
    verify_claims(items, segs)
    assign_ids(items, IdAllocator())
    return KbContext(items=items, segments=segs)


CFG = GuardConfig()
