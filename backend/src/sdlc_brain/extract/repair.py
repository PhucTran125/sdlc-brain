"""Sửa có đích: chỉ sinh lại các mục bị phát hiện chặn hoặc bị câu trả lời của BA ảnh hưởng."""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from ..core.models import Feature, Item
from ..guard.findings import Finding
from .batches import CODE_FIELDS, KIND_CLASSES
from .prompts import GUIDES

KIND_ORDER = ["TERM", "ACT", "ENT", "PROC", "RULE", "Q", "FEAT", "TC"]
KIND_BY_CRITERION = {"A08": "TC", "A06": "FEAT"}
NEW_ITEM_KIND = {"T06": "RULE", "T07": "Q"}
NEW_ITEM = "(mục mới)"

REPAIR_RULES = """Đây là lượt SỬA, không phải trích xuất lại từ đầu.
- Chỉ trả về các mục đã sửa và các mục mới cần thêm; không trả lại mục không nằm trong danh sách cần sửa.
- Mục sửa: đặt key đúng bằng id hiện có (ví dụ RULE-0001). Mục mới: đặt key mới ngắn, không trùng id nào.
- Tham chiếu tới mục đã có dùng đúng id của mục đó.
- Mỗi Claim vẫn phải có quote nguyên văn từ đúng một đoạn nguồn. Câu trả lời của BA là đoạn nguồn hạng 1, có thể trích.
- Không sửa điều không được nêu trong phát hiện hoặc câu trả lời."""


@dataclass(frozen=True)
class Answer:
    question_id: str
    text: str
    segment_id: str


def _strip(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _strip(v) for k, v in value.items() if k not in CODE_FIELDS or k == "id"}
    if isinstance(value, list):
        return [_strip(v) for v in value]
    return value


def item_json(item: Item) -> str:
    return json.dumps(_strip(item.model_dump(mode="json")), ensure_ascii=False, indent=1)


def _resolve(items: Sequence[Item], ref: str | None) -> Item | None:
    for item in items:
        if item.id == ref:
            return item
        if isinstance(item, Feature) and any(ac.id == ref for ac in item.acceptance):
            return item
    return None


def _kind_of(finding: Finding, target: Item) -> str:
    return KIND_BY_CRITERION.get(finding.criterion, target.type)


def plan_targets(
    items: Sequence[Item], findings: Iterable[Finding], answered: Iterable[str] = ()
) -> dict[str, dict[str, list[Finding]]]:
    plan: dict[str, dict[str, list[Finding]]] = {}
    for f in findings:
        if f.severity != "blocker" or f.fix_by != "extractor":
            continue
        target = _resolve(items, f.item or f.feature)
        if target is None and f.criterion in NEW_ITEM_KIND:
            plan.setdefault(NEW_ITEM_KIND[f.criterion], {}).setdefault(NEW_ITEM, []).append(f)
        elif target is not None and target.id is not None:
            plan.setdefault(_kind_of(f, target), {}).setdefault(target.id, []).append(f)
    by_id = {i.id: i for i in items}
    for q_id in answered:
        question = by_id.get(q_id)
        for ref in getattr(question, "blocks", []):
            target = _resolve(items, ref)
            if target is not None and target.id is not None:
                plan.setdefault(target.type, {}).setdefault(target.id, [])
    return plan


def _finding_line(f: Finding) -> str:
    quote = f' (trích: "{f.quote}")' if f.quote else ""
    return f"- {f.criterion}: {f.message}{quote}"


def repair_task(
    kind: str,
    targets: dict[str, list[Finding]],
    items: Sequence[Item],
    answers: Sequence[Answer],
    context: str,
) -> str:
    by_id = {i.id: i for i in items}
    blocks = []
    for ident, found in targets.items():
        item = by_id.get(ident)
        shown = item_json(item) if item else "(chưa có mục; hãy thêm mục mới)"
        lines = "\n".join(_finding_line(f) for f in found) or "- Cần cập nhật theo câu trả lời BA"
        blocks.append(f"### {ident}\n{shown}\nPhát hiện:\n{lines}")
    given = "\n".join(
        f"- Trả lời cho {a.question_id} (đoạn {a.segment_id}): {a.text}" for a in answers
    )
    answer_part = f"\n\nCâu trả lời của BA:\n{given}" if given else ""
    return (
        f"{REPAIR_RULES}\n\nLoại mục: {kind}\n{GUIDES[kind]}{context}\n\n"
        "Các mục cần sửa:\n" + "\n\n".join(blocks) + answer_part
    )


def repair_kinds(plan: dict[str, Any]) -> list[str]:
    return [k for k in KIND_ORDER if k in plan and k in KIND_CLASSES]


def merge(items: list[Item], fixed: Sequence[Item]) -> list[Item]:
    replaced = {i.key: i for i in fixed}
    out: list[Item] = []
    for item in items:
        if item.id in replaced:
            new = replaced.pop(item.id)
            new.id = item.id
            out.append(new)
        else:
            out.append(item)
    out.extend(replaced.values())
    return out
