"""Một lô chia thành các phần việc nối tiếp cho agent.

Luật kiểm, cấp mã, guard và vòng sửa dùng lại đúng phần của pipeline; khác ở hai chỗ:
tài liệu dài được chia theo tiêu đề để vừa một phản hồi, và mục sai được trả lại kèm lý do
trong khi mục đúng được giữ, thay vì bỏ âm thầm hay bắt gửi lại tất cả.
"""

from __future__ import annotations

import copy
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field, replace
from itertools import groupby
from typing import Any, Literal

from pydantic import BaseModel, ValidationError

from ..core.models import Feature, Item, Question, pin_keys
from ..core.segment import Segment
from ..extract import ExtractionOutcome, Extractor
from ..extract.batches import CODE_FIELDS, KIND_CLASSES
from ..extract.postprocess import Rejection, dedupe, sanitize
from ..extract.prompts import GUIDES, SYSTEM, defang, render_context
from ..extract.repair import item_json, merge, plan_targets, repair_kinds, repair_task
from ..extract.run import clear_ids
from ..guard import GuardConfig
from ..guard.findings import Finding
from ..llm import LLMError, LLMProvider, Profile, Request, Response
from ..llm.schema import strict_schema
from ..pipeline.steps import Inputs, RunResult, blocker_signature, can_self_repair, evaluate
from . import consolidate as tidy

MAX_TRIES = 3
MAX_REPLY_CHARS = 45_000
PART_CHARS = 12_000
REPAIRS_PER_STEP = 6
REPAIR_CHARS = 10_000
SHOWN_REASONS = 20
SHOWN_WARNINGS = 30
CONTEXT_CHARS = 11_000
ADDITIONS_PER_STEP = 6
LISTED = [(("FEAT", "TERM", "ACT", "ENT"), ("GOP",)), (("RULE", "Q"), ("GOP", "DONG_CAU_HOI"))]
DECISIONS: dict[str, type[BaseModel]] = {
    "GOP": tidy.Merge,
    "DONG_CAU_HOI": tidy.Closing,
    "TIEU_CHI": tidy.Addition,
    "GAN_QUY_TAC": tidy.Link,
}
OPTIONAL = ("gop", "bo_sung", "gan")
NAMED_BY = {
    "GOP": "giu",
    "DONG_CAU_HOI": "cau_hoi",
    "TIEU_CHI": "ma",
    "GAN_QUY_TAC": "tinh_nang",
}
HIDDEN = CODE_FIELDS | {"key", "covers"}
Decision = tidy.Merge | tidy.Closing | tidy.Addition | tidy.Link
Mode = Literal["trich", "gop", "bo_sung", "gan", "sua"]
GROUPS: list[list[str]] = [["TERM", "ACT", "ENT", "PROC", "RULE", "Q"], ["FEAT", "TC"]]
VERDICTS = {
    "PASS": "Đạt",
    "PASS_WITH_WARNINGS": "Đạt, có cảnh báo",
    "FAIL": "Cần BA trả lời câu hỏi",
    "ESCALATED": "Còn lỗi, cần người xử lý",
}
EXTRACT_TASK = (
    "Phần {part} trên {total} của tài liệu. Trích các mục loại {kinds} từ phần này. "
    "Gửi ket_qua dạng {{LOẠI: [các mục]}}, bỏ qua loại không có. "
    "Đặt key bắt đầu bằng p{part}_ để không trùng phần khác. "
    "Mục đã có ở danh sách dưới thì tham chiếu bằng key, không tạo lại."
)
NO_BASIS = (
    "\n\nGửi ket_qua dạng {LOẠI: [các mục đã sửa]}. Nếu nguồn không đủ căn cứ để sửa thì "
    "không bịa và không gán liên kết cho đủ: gửi {}. Lô sẽ chuyển cho người xử lý."
)


HOW_TO_FIX = "Gửi lại cùng buoc, chỉ gồm các mục trong can_sua. Mục khác đã được giữ."
MAY_WITHDRAW = " Mục không sửa được thì không gửi lại; gửi {} để bỏ hết."


class HandsOffProvider(LLMProvider):
    def __init__(self, agent: str) -> None:
        super().__init__(Profile(name="agent", adapter="fake", model=agent))

    def _complete(self, request: Request) -> Response:
        raise LLMError("phần việc này do agent của người dùng làm")


@dataclass(frozen=True)
class Step:
    number: int
    kinds: tuple[str, ...]
    task: str
    segments: tuple[Segment, ...]
    mode: Mode = "trich"
    repeats_document: bool = False
    listing: str = ""
    targets: tuple[str, ...] = ()

    @property
    def repair(self) -> bool:
        return self.mode == "sua"

    @property
    def ident(self) -> str:
        return f"b{self.number}"


@dataclass
class Draft:
    good: dict[str, Item] = field(default_factory=dict)
    bad: dict[str, Item | None] = field(default_factory=dict)
    rejected: list[Rejection] = field(default_factory=list)
    decisions: dict[str, Decision] = field(default_factory=dict)
    tries: int = 0


def _cost(segments: list[Segment]) -> int:
    return sum(len(s.text) + 12 for s in segments)


def _by_file(segments: list[Segment]) -> list[list[Segment]]:
    return [list(group) for _, group in groupby(segments, key=lambda s: s.raw)]


def _cut(segments: list[Segment], budget: int) -> list[list[Segment]]:
    if _cost(segments) <= budget or len(segments) == 1:
        return [segments]
    levels = [len(s.heading_path) for s in segments[1:] if s.kind == "heading"]
    if not levels:
        half = len(segments) // 2
        return [*_cut(segments[:half], budget), *_cut(segments[half:], budget)]
    top = min(levels)
    pieces: list[list[Segment]] = [[segments[0]]]
    for segment in segments[1:]:
        if segment.kind == "heading" and len(segment.heading_path) == top:
            pieces.append([])
        pieces[-1].append(segment)
    parts: list[list[Segment]] = []
    for piece in pieces:
        if parts and _cost(parts[-1]) + _cost(piece) <= budget:
            parts[-1] = parts[-1] + piece
        else:
            parts += _cut(piece, budget)
    return parts


def split_parts(segments: list[Segment], budget: int = PART_CHARS) -> list[list[Segment]]:
    parts: list[list[Segment]] = []
    for file in _by_file(segments):
        waiting: list[Segment] = []
        for part in _cut(file, budget):
            waiting = [*waiting, *part]
            if any(s.kind != "heading" for s in part):
                parts.append(waiting)
                waiting = []
        if waiting:
            parts.append(waiting)
    return parts


def render_part(segments: tuple[Segment, ...], ranks: dict[str, int]) -> str:
    lines: list[str] = []
    place: tuple[str, list[str]] | None = None
    for segment in segments:
        path = segment.heading_path
        above = path[:-1] if segment.kind == "heading" and path[-1:] == [segment.text] else path
        if place is None or place[0] != segment.raw:
            lines.append(f"Nguồn: {segment.raw} (hạng {ranks.get(segment.raw, 3)})")
        if segment.kind != "heading" and (place is None or place != (segment.raw, above)):
            lines.append("Mục: " + defang(" > ".join(above)))
        place = (segment.raw, path)
        lines.append(f"[{segment.id}] {defang(segment.text)}")
    return "<tai_lieu>\n" + "\n".join(lines) + "\n</tai_lieu>"


def _name(kind: str, index: int, raw: Any) -> str:
    if not isinstance(raw, dict):
        return kind
    return str(raw.get(NAMED_BY.get(kind, "key")) or f"{kind}[{index}]")


def _schema(kind: str) -> dict[str, Any]:
    if kind in DECISIONS:
        return strict_schema(DECISIONS[kind], hide=HIDDEN)
    return strict_schema(KIND_CLASSES[kind], hide=CODE_FIELDS)


def _shape_reason(key: str, error: ValidationError) -> str:
    found = error.errors(include_url=False, include_input=False)[:4]
    where = "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in found)
    return f"mục {key} sai khuôn: {where}"


def _claim_reasons(rejected: list[Rejection]) -> Iterator[str]:
    explained = {r.item_key for r in rejected if r.reason == "claim_unverified"}
    for r in rejected:
        name = f'mục {r.item_key} ("{r.item_title}")'
        if r.reason == "claim_unverified":
            yield (
                f'{name}: câu "{r.text}" có quote không phải trích nguyên văn, liên tục '
                "trong đúng đoạn segment_id"
            )
        elif r.item_key not in explained:
            yield f"{name}: thiếu phần bắt buộc nên không dùng được"


def _reference_reasons(item: Item) -> Iterator[str]:
    for name in ("related", "open_questions"):
        for ref in getattr(item, name):
            if " " in ref.strip():
                yield (
                    f"mục {item.key}: {name} chỉ nhận key hoặc id, không nhận câu chữ "
                    f'("{ref[:60]}"); điều cần hỏi thì tạo mục Q'
                )


def _acceptance_reasons(item: Item) -> Iterator[str]:
    for ac in item.acceptance if isinstance(item, Feature) else []:
        empty = [name for name in ("given", "then") if not getattr(ac, name)]
        if empty:
            yield (
                f'mục {item.key}: tiêu chí "{ac.title}" thiếu {", ".join(empty)}; '
                "bổ sung từ tài liệu, không có căn cứ thì bỏ tiêu chí này"
            )


class WorkSession:
    def __init__(
        self,
        segments: list[Segment],
        ranks: dict[str, int],
        cfg: GuardConfig,
        *,
        agent: str = "agent",
        existing_ids: set[str] | None = None,
        on_change: Callable[[WorkSession], None] | None = None,
    ) -> None:
        self.segments = segments
        self.by_id = {s.id: s for s in segments}
        self.ranks = ranks
        self.inputs = Inputs(
            segments, ranks, Extractor(HandsOffProvider(agent)), cfg, None, existing_ids or set()
        )
        self.on_change = on_change
        self.parts = sorted(split_parts(segments), key=lambda p: ranks.get(p[0].raw, 3))
        self.items: list[Item] = []
        self.rejections: list[Rejection] = []
        self.log: list[dict[str, Any]] = []
        self.result: RunResult | None = None
        self.failed: str | None = None
        self._previous: RunResult | None = None
        self._plan: dict[str, dict[str, list[Finding]]] = {}
        self._queue: list[tuple[int, int]] = [
            (part, group) for part in range(len(self.parts)) for group in range(len(GROUPS))
        ]
        self._repairs: list[tuple[str, list[str]]] = []
        self._phases: list[Callable[[], list[Step]]] = []
        if len(self.parts) > 1:
            self._phases = [self._merge_steps, self._addition_steps, self._link_steps]
        self._settled: set[str] | None = None
        self._tidying: list[Step] = []
        self.merged: list[dict[str, Any]] = []
        self.closed: list[dict[str, str]] = []
        self.linked: list[dict[str, Any]] = []
        self._shapes: set[str] = set()
        self._draft = Draft()
        self._count = 0
        self._started = time.monotonic()
        self._lock = threading.Lock()
        self.step: Step | None = self._next_step()

    @property
    def status(self) -> str:
        if self.failed:
            return "loi"
        return "xong" if self.step is None else "dang_lam"

    def brief(self) -> dict[str, Any]:
        with self._lock:
            view = self._state(full=True)
            return {"quy_tac": SYSTEM, **view} if self.step is not None else view

    def submit(self, step_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if self.step is None:
                return {"nhan": False, "ly_do": ["lô này không còn phần việc"], **self._state()}
            if step_id != self.step.ident:
                reason = f"đang chờ phần việc {self.step.ident}, không phải {step_id}"
                return {"nhan": False, "ly_do": [reason], **self._state()}
            reply = self._judge(self._read(payload))
            if self.on_change:
                self.on_change(self)
            return reply

    def _judge(self, reasons: list[str]) -> dict[str, Any]:
        draft = self._draft
        draft.tries += 1
        last = draft.tries >= MAX_TRIES
        kept = [*draft.good.values()]
        if reasons and last:
            saved, _ = sanitize([copy.deepcopy(i) for i in draft.bad.values() if i], self.by_id)
            kept += saved
        optional = self.step is not None and self.step.mode != "trich"
        accepted = not reasons or (last and (bool(kept) or optional))
        self._note(accepted, reasons, len(kept) + len(draft.decisions))
        if accepted:
            self.rejections.extend(draft.rejected)
            self._take(kept)
            return {"nhan": True, "ly_do": reasons[:SHOWN_REASONS], **self._state()}
        if last:
            self.failed = f"phần việc {self.step.ident if self.step else ''} sai {MAX_TRIES} lần"
            self.step = None
            return {"nhan": False, "ly_do": reasons[:SHOWN_REASONS], **self._state()}
        assert self.step is not None
        return {
            "nhan": False,
            "trang_thai": "dang_lam",
            "buoc": self.step.ident,
            "da_giu": len(draft.good) + len(draft.decisions),
            "can_sua": list(draft.bad),
            "ly_do": reasons[:SHOWN_REASONS],
            "cach_sua": HOW_TO_FIX + (MAY_WITHDRAW if self.step.mode in OPTIONAL else ""),
        }

    def _state(self, *, full: bool = False) -> dict[str, Any]:
        if self.failed:
            return {"trang_thai": "loi", "loi": self.failed}
        if self.step is None:
            return {"trang_thai": "xong", "tom_tat": self._summary()}
        return {"trang_thai": "dang_lam", "phan_viec": self._view(self.step, full)}

    def _view(self, step: Step, full: bool) -> dict[str, Any]:
        view: dict[str, Any] = {
            "buoc": step.ident,
            "loai": list(step.kinds),
            "sua": step.repair,
            "con_lai": len(self._queue)
            + len(self._tidying)
            + len(self._repairs)
            + len(self._phases),
            "huong_dan": step.task,
        }
        new = [k for k in step.kinds if k not in self._shapes]
        if full or new:
            self._shapes.update(step.kinds)
            view["khuon_json"] = {k: _schema(k) for k in step.kinds}
        if full or not step.repeats_document:
            view["tai_lieu"] = step.listing or render_part(step.segments, self.ranks)
        return view

    def _summary(self) -> dict[str, Any]:
        assert self.result is not None
        found = self.result.findings
        warnings = [f"{f.criterion}: {f.message}" for f in found if f.severity == "warning"]
        return {
            "ket_luan": VERDICTS[self.result.verdict],
            "so_muc": dict(Counter(i.type for i in self.result.items)),
            "so_vong": self.result.round_no,
            "chan": [f"{f.criterion}: {f.message}" for f in found if f.severity == "blocker"][
                :SHOWN_WARNINGS
            ],
            "so_canh_bao": len(warnings),
            "canh_bao": warnings[:SHOWN_WARNINGS],
            "cau_hoi_cho_ba": [
                {"cau_hoi": i.title, "dang_chan": i.blocking}
                for i in self.result.items
                if isinstance(i, Question) and i.state == "open"
            ],
            "da_gop": sum(len(m["bo"]) for m in self.merged),
            "cau_hoi_da_dong": self.closed,
            "da_gan": sum(len(x["quy_tac"]) for x in self.linked),
            "quy_tac_chua_gan": sum(f.criterion == "A06" for f in found),
        }

    def _note(self, accepted: bool, reasons: list[str], count: int) -> None:
        assert self.step is not None
        self.log.append(
            {
                "buoc": self.step.ident,
                "loai": list(self.step.kinds),
                "sua": self.step.repair,
                "doan": [s.id for s in (*self.step.segments[:1], *self.step.segments[-1:])],
                "lan": self._draft.tries,
                "nhan": accepted,
                "so_muc": count,
                "ly_do": reasons,
                "quyet_dinh": [d.model_dump(mode="json") for d in self._draft.decisions.values()],
                "giay": round(time.monotonic() - self._started, 1),
            }
        )

    def _read(self, payload: dict[str, Any]) -> list[str]:
        assert self.step is not None
        wrong = [k for k in payload if k not in self.step.kinds]
        if wrong or not all(isinstance(v, list) for v in payload.values()):
            kinds = ", ".join(self.step.kinds)
            return [f"ket_qua chỉ nhận danh sách mục theo loại {kinds}; không nhận {wrong}"]
        reasons: list[str] = []
        optional = self.step.mode in OPTIONAL
        waiting: set[str] = set() if optional else set(self._draft.bad)
        if optional:
            self._draft.bad = {}
        self._draft.rejected = []
        for kind, entries in payload.items():
            read = self._read_decision if kind in DECISIONS else self._read_item
            for index, raw in enumerate(entries):
                reasons += read(kind, index, raw)
        sent = {_name(k, n, e) for k, v in payload.items() for n, e in enumerate(v)}
        return [*reasons, *(f"mục {k} vẫn chưa sửa" for k in sorted(waiting - sent))]

    def _read_item(self, kind: str, index: int, raw: Any) -> list[str]:
        key = _name(kind, index, raw)
        if key in self._draft.good or self._is_taken(key):
            return [f"mục {key}: key đã dùng cho mục khác; đặt key mới"]
        try:
            item: Any = KIND_CLASSES[kind].model_validate(raw)
        except ValidationError as exc:
            self._draft.bad[key] = None
            return [_shape_reason(key, exc)]
        clear_ids([item])
        kept, rejected = sanitize([copy.deepcopy(item)], self.by_id)
        reasons = [
            *_reference_reasons(item),
            *_acceptance_reasons(item),
            *_claim_reasons(rejected),
        ]
        if reasons or not kept:
            self._draft.bad[key] = item
            self._draft.rejected += rejected
            return reasons
        self._draft.bad.pop(key, None)
        self._draft.good[key] = kept[0]
        return []

    def _read_decision(self, kind: str, index: int, raw: Any) -> list[str]:
        name = _name(kind, index, raw)
        try:
            made: Any = DECISIONS[kind].model_validate(raw)
        except ValidationError as exc:
            self._draft.bad[name] = None
            return [_shape_reason(name, exc)]
        reasons = self._decision_reasons(made)
        if reasons:
            self._draft.bad[name] = None
            return reasons
        self._draft.bad.pop(name, None)
        self._draft.decisions[f"{kind}:{name}"] = made
        return []

    def _decision_reasons(self, made: Decision) -> list[str]:
        if isinstance(made, tidy.Closing):
            return tidy.closing_reasons(made, self.items)
        if isinstance(made, tidy.Addition):
            return self._addition_reasons(made)
        if isinstance(made, tidy.Link):
            offered = {r.key for r in tidy.loose_rules(self.items)}
            return tidy.link_reasons(made, self.items, offered)
        others = [d for d in self._draft.decisions.values() if isinstance(d, tidy.Merge)]
        used = {k for d in others for k in (d.giu, *d.bo)}
        twice = sorted(used & {made.giu, *made.bo})
        if twice:
            return [f"mục {', '.join(twice)} đã nằm trong nhóm khác; mỗi mục chỉ ở một nhóm"]
        return tidy.merge_reasons(made, self.items, self.by_id, self.ranks)

    def _addition_reasons(self, made: tidy.Addition) -> list[str]:
        assert self.step is not None
        found = [i for i in self.items if i.key == made.tinh_nang and isinstance(i, Feature)]
        if made.tinh_nang not in self.step.targets or not found:
            return [f"mục {made.ma}: {made.tinh_nang} không nằm trong các tính năng cần bổ sung"]
        if self._is_taken(f"{made.ma}_tc") or f"TIEU_CHI:{made.ma}" in self._draft.decisions:
            return [f"mục {made.ma}: ma đã dùng; đặt ma mới"]
        same = [ac.title for ac in found[0].acceptance if ac.title == made.tieu_chi.title]
        if same:
            return [f'mục {made.ma}: tính năng đã có tiêu chí "{same[0]}"']
        probe = found[0].model_copy(
            update={"key": made.ma, "title": made.tieu_chi.title, "acceptance": [made.tieu_chi]}
        )
        gaps = [*_acceptance_reasons(probe)]
        thin = tidy.thin_test(made.testcase)
        if thin:
            gaps.append(f"mục {made.ma}: testcase thiếu {', '.join(thin)}")
        _, rejected = sanitize([probe], self.by_id)
        return [*gaps, *_claim_reasons(rejected)]

    def _is_taken(self, key: str) -> bool:
        assert self.step is not None
        return not self.step.repair and any(i.key == key for i in self.items)

    def _take(self, kept: list[Item]) -> None:
        assert self.step is not None
        self.items = merge(self.items, kept) if self.step.repair else [*self.items, *kept]
        orphans = tidy.orphan_tests(self.items)
        self.rejections += [Rejection(i.key, i.title, "item_dropped", i.title) for i in orphans]
        self.items = [i for i in self.items if i not in orphans]
        for made in self._draft.decisions.values():
            self._carry_out(made)
        self._draft = Draft()
        while self._phases and not (self._queue or self._tidying):
            self._tidying = self._phases.pop(0)()
        if not self._repairs and self._has_new_features():
            self._tidying = self._listing_steps(*LISTED[0])
        waiting = self._queue or self._tidying or self._repairs
        self.step = self._next_step() if waiting else self._finish_round()

    def _carry_out(self, made: Decision) -> None:
        by_key = {i.key: i for i in self.items}
        if isinstance(made, tidy.Merge):
            if not all(k in by_key for k in (made.giu, *made.bo)):
                return
            lost = [by_key[k] for k in made.bo]
            self.merged.append(
                {"giu": tidy.told(by_key[made.giu]), "bo": [tidy.told(i) for i in lost]}
            )
            self.rejections += [Rejection(i.key, i.title, "duplicate", made.giu) for i in lost]
            self.items = tidy.apply_merge(self.items, made)
        elif isinstance(made, tidy.Closing):
            asked, answer = by_key.get(made.cau_hoi), by_key.get(made.tra_loi_o)
            if asked and answer:
                said = answer.claims()[0].text
                self.closed.append({"cau_hoi": asked.title, "tra_loi": said})
                tidy.apply_closing(self.items, made)
        elif isinstance(made, tidy.Link):
            if not made.quy_tac:
                return
            rules = [tidy.told(by_key[k]) for k in made.quy_tac]
            self.linked.append({"tinh_nang": by_key[made.tinh_nang].title, "quy_tac": rules})
            tidy.apply_link(self.items, made)
        else:
            self.items = tidy.apply_addition(self.items, made)

    def _merge_steps(self) -> list[Step]:
        self.items = tidy.merge_same_titles(self.items)
        self.items, duplicates = dedupe(self.items, self.by_id, self.ranks)
        self.rejections += duplicates
        return [step for types, kinds in LISTED for step in self._listing_steps(types, kinds)]

    def _listing_steps(self, types: tuple[str, ...], kinds: tuple[str, ...]) -> list[Step]:
        chosen = [i for i in self.items if i.type in types]
        task = tidy.MERGE_TASK + (tidy.CLOSE_TASK if len(kinds) > 1 else "") + tidy.NOTHING
        return [
            Step(0, kinds, task, (), "gop", listing=text)
            for text in tidy.catalogues(chosen, self.ranks, self.by_id)
        ]

    def _feature_keys(self) -> set[str]:
        return {i.key for i in self.items if isinstance(i, Feature)}

    def _has_new_features(self) -> bool:
        if self._settled is None or self._feature_keys() <= self._settled:
            return False
        self._settled = self._feature_keys()
        return True

    def _addition_steps(self) -> list[Step]:
        cited = {c.segment_id for i in self.items for c in i.claims()}
        steps: list[Step] = []
        group: list[Feature] = []
        features = [i for i in self.items if isinstance(i, Feature)]
        for feature in [f for f in features if tidy.needs_more(f, self.segments, cited)]:
            full = len(group) >= ADDITIONS_PER_STEP
            if group and (full or _cost(self._homes([*group, feature])) > PART_CHARS):
                steps.append(self._addition_step(group, cited))
                group = []
            group.append(feature)
        return [*steps, self._addition_step(group, cited)] if group else steps

    def _link_steps(self) -> list[Step]:
        features = [i for i in self.items if isinstance(i, Feature)]
        rules = tidy.loose_rules(self.items)
        return [
            Step(0, ("GAN_QUY_TAC",), tidy.LINK_TASK + tidy.NOTHING, (), "gan", listing=text)
            for text in tidy.link_lists(rules, features, self.ranks, self.by_id)
        ]

    def _homes(self, features: list[Feature]) -> list[Segment]:
        wanted = {s.id for f in features for s in tidy.home(f, self.segments)}
        return [s for s in self.segments if s.id in wanted]

    def _addition_step(self, features: list[Feature], cited: set[str]) -> Step:
        lines = "\n".join(tidy.describe(f, self.segments, cited) for f in features)
        task = f"{tidy.ADD_TASK}\n{lines}{tidy.NOTHING}"
        keys = tuple(f.key for f in features)
        return Step(0, ("TIEU_CHI",), task, tuple(self._homes(features)), "bo_sung", targets=keys)

    def _known(self) -> str:
        known = [(i.key, i.type, i.title) for i in self.items]
        context = render_context(known)
        while len(context) > CONTEXT_CHARS:
            known = [k for k in known if k[1] != "TC"] if len(known) > 1 else []
            known = known[len(known) // 8 + 1 :]
            context = render_context(known)
        return context

    def _next_step(self) -> Step:
        self._count += 1
        if self._tidying:
            return replace(self._tidying.pop(0), number=self._count)
        if self._repairs:
            return self._repair_step(*self._repairs.pop(0))
        part, group = self._queue.pop(0)
        kinds = GROUPS[group]
        task = EXTRACT_TASK.format(part=part + 1, total=len(self.parts), kinds=", ".join(kinds))
        guides = "\n".join(GUIDES[k] for k in kinds) if part == 0 else ""
        text = "\n".join(t for t in (task, guides) if t) + self._known()
        return Step(self._count, tuple(kinds), text, tuple(self.parts[part]), "trich", group > 0)

    def _repair_step(self, kind: str, idents: list[str]) -> Step:
        targets = {i: self._plan[kind][i] for i in idents}
        task = repair_task(kind, targets, self.items, [], self._known()) + NO_BASIS
        return Step(self._count, (kind,), task, self._sources(targets), "sua")

    def _sources(self, targets: dict[str, list[Finding]]) -> tuple[Segment, ...]:
        cited = {f.segment_id for found in targets.values() for f in found if f.segment_id}
        for item in self.items:
            if item.id in targets:
                cited |= {c.segment_id for c in item.claims()}
        near: list[Segment] = []
        for index, segment in enumerate(self.segments):
            window = self.segments[max(0, index - 1) : index + 2]
            if any(s.id in cited for s in window):
                near.append(segment)
        chosen = near or self.parts[0]
        while _cost(chosen) > PART_CHARS * 1.4:
            chosen = chosen[: len(chosen) * 3 // 4]
        return tuple(chosen)

    def _plan_repairs(self, result: RunResult) -> list[tuple[str, list[str]]]:
        self._plan = plan_targets(result.items, result.findings)
        size = {i.id: len(item_json(i)) for i in result.items}
        steps: list[tuple[str, list[str]]] = []
        for kind in repair_kinds(self._plan):
            chunk: list[str] = []
            for ident in self._plan[kind]:
                heavy = sum(size.get(i, 0) for i in [*chunk, ident]) > REPAIR_CHARS
                if chunk and (heavy or len(chunk) >= REPAIRS_PER_STEP):
                    steps.append((kind, chunk))
                    chunk = []
                chunk.append(ident)
            steps.append((kind, chunk))
        return steps

    def _finish_round(self) -> Step | None:
        before = self._previous
        if before is None:
            self.items, duplicates = dedupe(self.items, self.by_id, self.ranks)
            self.rejections += duplicates
        result = evaluate(
            self.items,
            ExtractionOutcome(items=self.items, rejections=self.rejections),
            self.inputs,
            before.round_no + 1 if before else 1,
            blocker_signature(before.findings) if before else None,
        )
        if can_self_repair(result):
            self._repairs = self._plan_repairs(result)
        if self._repairs:
            pin_keys(result.items)
            self._settled = self._feature_keys() if len(self.parts) > 1 else None
            self._previous = result
            return self._next_step()
        self.result = result
        return None
