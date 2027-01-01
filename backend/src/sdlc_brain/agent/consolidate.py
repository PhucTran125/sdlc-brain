"""Gộp cuối lô: các phần được đọc riêng nên cần ghép lại thành một bộ mục.

Agent chỉ quyết định mục nào nói cùng một điều và câu hỏi nào đã có đáp án; code thực hiện việc
gộp, chuyển tham chiếu, và từ chối lượt gộp làm mất số liệu hoặc bỏ điều đã chốt.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Iterator
from itertools import combinations, product
from typing import Any

from pydantic import BaseModel

from ..core.models import (
    AcceptanceCriterion,
    Claim,
    Entity,
    Feature,
    Item,
    Question,
    Rule,
    Term,
    TestCase,
)
from ..core.segment import Segment
from ..core.text import normalize
from ..extract.prompts import defang

CATALOGUE_CHARS = 30_000
HOME_CHARS = 7_000
NEAR = 3
DECIDED_RANK = 1
UNREAD_SHARE = 0.5
MERGEABLE = {"TERM", "ACT", "ENT", "RULE", "FEAT", "Q"}

MERGE_TASK = (
    "Các phần tài liệu được đọc riêng nên có mục trùng. Đọc danh sách, mỗi dòng gồm key, hạng "
    "nguồn và nội dung. Gửi GOP: mỗi nhóm nói CÙNG MỘT điều là {giu, bo}. "
    "giu là mục đầy đủ, cụ thể hơn; bo là các mục bị gộp vào. "
    "Tính năng: gộp khi cùng một thao tác của cùng vai trò, kể cả khi tên khác nhau, hoặc khi một "
    "bản chỉ nêu phần kiểm lỗi hay một màn hình của thao tác đó; máy chủ giữ mọi tiêu chí. "
    "Không gộp hai mục chỉ liên quan nhau, một mục là trường hợp riêng của mục kia, "
    "hoặc hai mục nói khác nhau."
)
CLOSE_TASK = (
    " Gửi DONG_CAU_HOI cho câu hỏi (Q) đã được một quy tắc trong danh sách trả lời trọn vẹn: "
    "{cau_hoi, tra_loi_o}. Câu hỏi nêu hai nguồn nói khác nhau thì chỉ đóng khi nguồn "
    "hạng 0 đã chốt."
)
ADD_TASK = (
    "Các tính năng dưới đây thiếu tiêu chí cho luồng chính, hoặc còn nhiều đoạn chưa được trích. "
    "Đọc tai_lieu và bổ sung tiêu chí còn thiếu: luồng chính trước, rồi từng luồng thay thế, "
    "ngoại lệ chưa có. Mỗi mục TIEU_CHI gồm ma (bắt đầu bằng bs), tinh_nang (key), tieu_chi và "
    "testcase của tiêu chí đó. Given, When, Then phải trích từ tai_lieu; không lặp tiêu chí đã có."
)
LINK_TASK = (
    "Danh sách gồm các quy tắc chưa gắn với tính năng nào, rồi tới các tính năng. Gửi GAN_QUY_TAC: "
    "mỗi mục là {tinh_nang, quy_tac: [key]} khi quy tắc chi phối đúng thao tác của tính năng đó. "
    "Một quy tắc có thể thuộc nhiều tính năng. Quy tắc chung toàn hệ thống, lộ trình, hoặc thuộc "
    "việc chưa có tính năng thì bỏ qua, không gán cho đủ: người duyệt sẽ xem."
)
NOTHING = "\n\nKhông có gì đúng yêu cầu thì gửi {}: đó là kết quả hợp lệ, không cố tìm cho đủ."


class Merge(BaseModel):
    giu: str
    bo: list[str]


class Closing(BaseModel):
    cau_hoi: str
    tra_loi_o: str


class Link(BaseModel):
    tinh_nang: str
    quy_tac: list[str]


class DerivedTest(TestCase):
    __test__ = False
    key: str = ""
    covers: list[str] = []


class Addition(BaseModel):
    ma: str
    tinh_nang: str
    tieu_chi: AcceptanceCriterion
    testcase: DerivedTest


def _plain(text: str) -> str:
    return normalize(text).casefold()


def told(item: Item) -> str:
    return f"{item.title}: {item.claims()[0].text}" if item.claims() else item.title


def _numbers(claims: Iterable[Claim]) -> set[str]:
    return {n for c in claims for n in re.findall(r"\d+(?:[.,]\d+)*", c.text)}


def _is_proposal(item: Item) -> bool:
    first = item.claims()[:1]
    return any(c.inferred or "đề xuất" in _plain(c.text) for c in first)


def _rank(item: Item, segments: dict[str, Segment], ranks: dict[str, int]) -> int:
    found = [segments[c.segment_id].raw for c in item.claims()[:1] if c.segment_id in segments]
    return min((ranks.get(raw, 3) for raw in found), default=9)


def _signature(value: Any) -> str:
    if isinstance(value, Claim):
        return _plain(value.text)
    if isinstance(value, AcceptanceCriterion):
        return _plain(value.title)
    return value.model_dump_json() if isinstance(value, BaseModel) else str(value)


def _absorb(kept: Item, lost: Item) -> None:
    for name in type(kept).model_fields:
        ours, theirs = getattr(kept, name), getattr(lost, name)
        if isinstance(ours, list):
            seen = {_signature(v) for v in ours}
            setattr(kept, name, [*ours, *(v for v in theirs if _signature(v) not in seen)])
        elif ours is None and name != "id":
            setattr(kept, name, theirs)
    if isinstance(kept, Feature) and isinstance(lost, Feature):
        kept.backlog = kept.backlog and lost.backlog
    if isinstance(kept, Question) and isinstance(lost, Question):
        kept.blocking = kept.blocking or lost.blocking
    if isinstance(kept, Rule) and kept.exceptions:
        kept.no_known_exceptions = False


def _criterion_moves(kept: Item, lost: Item) -> dict[str, str]:
    if not isinstance(kept, Feature) or not isinstance(lost, Feature):
        return {}
    place = {_plain(ac.title): n for n, ac in enumerate(kept.acceptance, start=1)}
    moves: dict[str, str] = {}
    for n, ac in enumerate(lost.acceptance, start=1):
        target = f"{kept.key}#{place[_plain(ac.title)]}"
        moves |= {f"{lost.key}#{n}": target, **({ac.id: target} if ac.id else {})}
    for ac in lost.acceptance:
        ac.id = None
    return moves


def apply_merge(items: list[Item], merge: Merge) -> list[Item]:
    by_key = {i.key: i for i in items}
    kept = by_key[merge.giu]
    moved: dict[str, str] = {}
    for key in merge.bo:
        lost = by_key[key]
        _absorb(kept, lost)
        moved |= {key: kept.key, lost.id or key: kept.key, **_criterion_moves(kept, lost)}
    left = [i for i in items if i.key not in merge.bo]

    def follow(refs: list[str]) -> list[str]:
        return list(dict.fromkeys(moved.get(r, r) for r in refs))

    for item in left:
        item.remap(follow)
    kept.related = [r for r in kept.related if r != kept.key]
    return left


def thin_test(test: TestCase) -> list[str]:
    return [n for n in ("preconditions", "steps", "expected") if not getattr(test, n)]


def _loss_reasons(
    kept: Item, lost: Item, segments: dict[str, Segment], ranks: dict[str, int]
) -> Iterator[str]:
    rank = _rank(lost, segments, ranks)
    if rank <= DECIDED_RANK and _rank(kept, segments, ranks) > rank:
        yield f"mục {lost.key} từ nguồn đã chốt (hạng {rank}), phải là mục giu"
    if _is_proposal(kept) and not _is_proposal(lost):
        yield f"mục {kept.key} mới là đề xuất, không thay được {lost.key}"
    if isinstance(lost, Rule | Term):
        gone = sorted(_numbers(lost.claims()[:1]) - _numbers(kept.claims()))
        if gone:
            yield (
                f"mục {lost.key} có số {', '.join(gone)} mà {kept.key} không có; "
                "chọn mục cụ thể hơn làm giu, nếu hai mục nói khác nhau thì không gộp"
            )


def merge_reasons(
    merge: Merge, items: list[Item], segments: dict[str, Segment], ranks: dict[str, int]
) -> list[str]:
    by_key = {i.key: i for i in items}
    missing = [k for k in (merge.giu, *merge.bo) if k not in by_key]
    if missing:
        return [f"không có mục {', '.join(missing)}"]
    if not merge.bo or merge.giu in merge.bo or len(set(merge.bo)) < len(merge.bo):
        return [f"nhóm giữ {merge.giu}: bo phải gồm ít nhất một mục khác, không lặp"]
    kept = by_key[merge.giu]
    reasons: list[str] = []
    for lost in (by_key[k] for k in merge.bo):
        if lost.type != kept.type or kept.type not in MERGEABLE:
            reasons.append(f"mục {lost.key} và {kept.key} khác loại hoặc loại này không gộp được")
        elif not isinstance(kept, Feature | Question):
            reasons += _loss_reasons(kept, lost, segments, ranks)
    return reasons


def closing_reasons(closing: Closing, items: list[Item]) -> list[str]:
    by_key = {i.key: i for i in items}
    asked, answer = by_key.get(closing.cau_hoi), by_key.get(closing.tra_loi_o)
    if not isinstance(asked, Question) or not isinstance(answer, Rule | Term | Entity):
        return [f"câu hỏi {closing.cau_hoi}: cau_hoi phải là mục Q, tra_loi_o là quy tắc trả lời"]
    if _is_proposal(answer):
        return [f"câu hỏi {asked.key}: {answer.key} mới là đề xuất, chưa phải câu trả lời"]
    if asked.question.segment_id == answer.claims()[0].segment_id:
        return [f"câu hỏi {asked.key}: {answer.key} trích cùng đoạn đã gây ra câu hỏi"]
    return []


def apply_closing(items: list[Item], closing: Closing) -> None:
    for item in items:
        if isinstance(item, Question) and item.key == closing.cau_hoi:
            item.state = "answered"
            item.blocking = False
            item.related = list(dict.fromkeys([*item.related, closing.tra_loi_o]))


def orphan_tests(items: list[Item]) -> list[Item]:
    size = {i.key: len(i.acceptance) for i in items if isinstance(i, Feature)}

    def is_gone(ref: str) -> bool:
        key, _, place = ref.partition("#")
        return key in size and place.isdigit() and int(place) > size[key]

    return [
        i for i in items if isinstance(i, TestCase) and i.covers and all(map(is_gone, i.covers))
    ]


def merge_same_titles(items: list[Item]) -> list[Item]:
    first: dict[str, str] = {}
    for item in list(items):
        if isinstance(item, Feature):
            kept = first.setdefault(_plain(item.title), item.key)
            if kept != item.key:
                items = apply_merge(items, Merge(giu=kept, bo=[item.key]))
    return items


def _line(item: Item, segments: dict[str, Segment], ranks: dict[str, int]) -> str:
    said = item.claims()[0].text if item.claims() else ""
    if isinstance(item, Feature):
        story = segments.get(item.story_claim.segment_id)
        place = " > ".join(story.heading_path[-2:]) if story else ""
        said = f"{item.role}: {item.want}; mục: {place}"
        if item.acceptance:
            said += "; tiêu chí: " + "; ".join(ac.title for ac in item.acceptance)
    row = f"{item.key} | hạng {_rank(item, segments, ranks)} | {item.title} | {said}"
    return defang(" ".join(row.split()))


def catalogues(
    items: list[Item],
    ranks: dict[str, int],
    segments: dict[str, Segment],
    budget: int = CATALOGUE_CHARS,
) -> list[str]:
    if len(items) < 2:
        return []
    lines = [_line(i, segments, ranks) for i in items]
    if sum(len(line) + 1 for line in lines) <= budget:
        blocks = [lines]
    else:
        blocks = _blocks(lines, budget // 2)
    groups = [blocks[0]] if len(blocks) == 1 else [a + b for a, b in combinations(blocks, 2)]
    return [_framed(group) for group in groups]


def loose_rules(items: list[Item]) -> list[Rule]:
    features = [i for i in items if isinstance(i, Feature)]
    used = {r for f in features for r in f.rules}
    used |= {r for f in features for ac in f.acceptance for r in ac.rules}
    return [i for i in items if isinstance(i, Rule) and i.kind == "business" and i.key not in used]


def _blocks(lines: list[str], budget: int) -> list[list[str]]:
    blocks: list[list[str]] = [[]]
    for line in lines:
        if blocks[-1] and sum(len(x) + 1 for x in [*blocks[-1], line]) > budget:
            blocks.append([])
        blocks[-1].append(line)
    return blocks


def _framed(lines: list[str]) -> str:
    return "<tai_lieu>\n" + "\n".join(lines) + "\n</tai_lieu>"


def link_lists(
    rules: list[Rule],
    features: list[Feature],
    ranks: dict[str, int],
    segments: dict[str, Segment],
    budget: int = CATALOGUE_CHARS,
) -> list[str]:
    if not rules or not features:
        return []
    asked = _blocks([_line(r, segments, ranks) for r in rules], budget // 2)
    places = _blocks([_line(f, segments, ranks) for f in features], budget // 2)
    return [_framed(["Quy tắc:", *a, "Tính năng:", *b]) for a, b in product(asked, places)]


def link_reasons(link: Link, items: list[Item], offered: Collection[str]) -> list[str]:
    if not any(isinstance(i, Feature) and i.key == link.tinh_nang for i in items):
        return [f"không có tính năng {link.tinh_nang}"]
    strange = [r for r in link.quy_tac if r not in offered]
    if strange:
        wrong = ", ".join(strange)
        return [f"tính năng {link.tinh_nang}: {wrong} không có trong danh sách quy tắc"]
    return []


def apply_link(items: list[Item], link: Link) -> None:
    for item in items:
        if isinstance(item, Feature) and item.key == link.tinh_nang:
            item.rules = list(dict.fromkeys([*item.rules, *link.quy_tac]))


def _size(segments: list[Segment]) -> int:
    return sum(len(s.text) + 12 for s in segments)


def _shared(paths: list[list[str]]) -> list[str]:
    out: list[str] = []
    for names in zip(*paths, strict=False):
        if len(set(names)) > 1:
            break
        out.append(names[0])
    return out


def _under(path: list[str], file: list[Segment]) -> list[Segment]:
    return [s for s in file if path and s.heading_path[: len(path)] == path]


def _home_in_file(cited: list[Segment], file: list[Segment]) -> list[Segment]:
    shared = _shared([s.heading_path for s in cited])
    is_leaf = all(s.heading_path == shared for s in _under(shared, file))
    for path in (shared[:-1] if is_leaf else [], shared, cited[0].heading_path):
        section = _under(path, file)
        if section and _size(section) <= HOME_CHARS:
            return section
    places = [n for n, s in enumerate(file) if s in cited]
    near = [s for n, s in enumerate(file) if any(abs(n - p) <= NEAR for p in places)]
    while _size(near) > HOME_CHARS and len(near) > 1:
        near = near[: len(near) * 3 // 4]
    return near


def home(feature: Feature, segments: list[Segment]) -> list[Segment]:
    ids = {c.segment_id for c in feature.claims()}
    out: list[Segment] = []
    for raw in dict.fromkeys(s.raw for s in segments if s.id in ids):
        file = [s for s in segments if s.raw == raw]
        out += _home_in_file([s for s in file if s.id in ids], file)
    return out


def unread(section: list[Segment], cited: Collection[str]) -> list[str]:
    return [s.id for s in section if s.kind != "heading" and s.id not in cited]


def needs_more(feature: Feature, segments: list[Segment], cited: Collection[str]) -> bool:
    if feature.backlog:
        return False
    if all(ac.negative for ac in feature.acceptance):
        return True
    section = [s for s in home(feature, segments) if s.kind != "heading"]
    return len(unread(section, cited)) > UNREAD_SHARE * len(section)


def describe(feature: Feature, segments: list[Segment], cited: Collection[str]) -> str:
    have = "; ".join(f"{ac.title}{' (lỗi)' if ac.negative else ''}" for ac in feature.acceptance)
    left = ", ".join(unread(home(feature, segments), cited)) or "không"
    return (
        f"- {feature.key}: {defang(feature.title)}. Tiêu chí đã có: {defang(have) or 'chưa có'}. "
        f"Đoạn chưa mục nào trích: {left}"
    )


def apply_addition(items: list[Item], addition: Addition) -> list[Item]:
    for item in items:
        if isinstance(item, Feature) and item.key == addition.tinh_nang:
            item.acceptance.append(addition.tieu_chi)
            data = addition.testcase.model_dump() | {
                "key": f"{addition.ma}_tc",
                "covers": [f"{item.key}#{len(item.acceptance)}"],
            }
            return [*items, TestCase.model_validate(data)]
    return items
