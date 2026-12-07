"""Sinh file Markdown + YAML từ mô hình. Chạy bằng code nên luôn đúng template,
không phụ thuộc LLM."""

from __future__ import annotations

from typing import Any

import yaml

from .models import (
    Actor,
    Claim,
    Entity,
    Feature,
    Item,
    Process,
    Question,
    Rule,
    Term,
    TestCase,
    iter_claims,
)
from .segment import Segment

LABELS_VI = {
    "definition": "Định nghĩa",
    "aliases": "Từ đồng nghĩa",
    "examples": "Ví dụ",
    "description": "Mô tả",
    "can": "Được làm",
    "cannot": "Không được làm",
    "steps": "Các bước",
    "attributes": "Thuộc tính",
    "states": "Trạng thái",
    "transitions": "Chuyển trạng thái",
    "statement": "Phát biểu",
    "conditions": "Điều kiện áp dụng",
    "exceptions": "Ngoại lệ",
    "no_exceptions": "Không có ngoại lệ đã biết.",
    "goal": "Mục tiêu",
    "story": "User story",
    "scope": "Phạm vi",
    "scope_in": "Trong phạm vi",
    "scope_out": "Ngoài phạm vi",
    "acceptance": "Tiêu chí chấp nhận",
    "nfr": "Yêu cầu phi chức năng",
    "open_q": "Câu hỏi mở liên quan",
    "preconditions": "Điều kiện đầu",
    "expected": "Kết quả mong đợi",
    "test_data": "Dữ liệu test",
    "question": "Câu hỏi",
    "impact": "Tác động nếu trả lời khác giả định",
    "answer": "Trả lời (điền khi đã có)",
}

_DIR = {
    "TERM": "terms",
    "ACT": "actors",
    "PROC": "processes",
    "ENT": "entities",
    "RULE": "rules",
    "FEAT": "features",
    "TC": "testcases",
    "Q": "questions",
}


def item_path(item: Item) -> str:
    """Đường dẫn file trong kho, ví dụ kb/rules/RULE-0007.md."""
    assert item.id, "mục chưa có id"
    return f"kb/{_DIR[item.type]}/{item.id}.md"


def _tag(c: Claim) -> str:
    return f"{c.text} [{c.segment_id}]"


def _bullets(label: str, claims: list[Claim]) -> str:
    if not claims:
        return ""
    return f"\n## {label}\n" + "\n".join(f"- {_tag(c)}" for c in claims) + "\n"


def _sources(item: Item, segments: dict[str, Segment]) -> list[dict[str, Any]]:
    seen: set[tuple[str, str]] = set()
    out: list[dict[str, Any]] = []
    for c in iter_claims(item):
        k = (c.segment_id, c.quote)
        if k in seen:
            continue
        seen.add(k)
        seg = segments.get(c.segment_id)
        out.append(
            {
                "raw": seg.raw if seg else None,
                "loc": seg.loc if seg else None,
                "segment": c.segment_id,
                "quote": c.quote,
                "match": c.match,
            }
        )
    return out


def _frontmatter(item: Item, segments: dict[str, Segment]) -> dict[str, Any]:
    fm: dict[str, Any] = {
        "id": item.id,
        "type": item.type,
        "status": item.status,
        "title": item.title,
        "owner": item.owner,
    }
    if isinstance(item, TestCase):
        fm["source"] = [{"derived_from": a} for a in item.covers]
        fm["covers"] = item.covers
        fm.update(
            kind=item.kind, level=item.level, technique=item.technique, priority=item.priority
        )
    else:
        fm["source"] = _sources(item, segments)
    if isinstance(item, Rule):
        fm["effective_from"] = item.effective_from
        fm["effective_to"] = item.effective_to
        if item.supersedes:
            fm["supersedes"] = item.supersedes
    if isinstance(item, Feature):
        fm["priority"] = item.priority
        fm["actors"] = item.actors
        fm["rules"] = item.rules
    if isinstance(item, Question):
        fm.update(
            state=item.state,
            asked_to=item.asked_to,
            due=item.due,
            blocking=item.blocking,
            blocks=item.blocks,
        )
    if isinstance(item, Term) and item.aliases:
        fm["aliases"] = item.aliases
    fm["related"] = item.related
    fm["code_refs"] = []
    fm["extraction"] = {"confidence": item.confidence, "open_questions": item.open_questions}
    return fm


def _body(item: Item, L: dict[str, str]) -> str:
    out: list[str] = []
    if isinstance(item, Term):
        out.append(f"## {L['definition']}\n{_tag(item.definition)}\n")
        out.append(_bullets(L["examples"], item.examples))
    elif isinstance(item, Actor):
        out.append(f"## {L['description']}\n{_tag(item.description)}\n")
        out.append(_bullets(L["can"], item.can))
        out.append(_bullets(L["cannot"], item.cannot))
    elif isinstance(item, Process):
        out.append(f"## {L['steps']} ({item.variant})\n")
        for n, s in enumerate(item.steps, 1):
            line = f"{n}. **{s.actor}**: {_tag(s.action)}"
            if s.result:
                line += f" → {s.result}"
            out.append(line)
            if s.exception:
                out.append(f"   - {L['exceptions']}: {_tag(s.exception)}")
        out.append("")
    elif isinstance(item, Entity):
        out.append(f"## {L['description']}\n{_tag(item.description)}\n")
        out.append(_bullets(L["attributes"], item.attributes))
        if item.states:
            out.append(f"\n## {L['states']}\n" + ", ".join(item.states) + "\n")
        if item.transitions:
            out.append(f"\n## {L['transitions']}")
            for t in item.transitions:
                extra = f" ({_tag(t.condition)})" if t.condition else ""
                by = f" bởi {t.by}" if t.by else ""
                out.append(f"- {t.from_state} → {t.to_state}{by}{extra}")
            out.append("")
    elif isinstance(item, Rule):
        out.append(f"## {L['statement']}\n{_tag(item.statement)}\n")
        out.append(_bullets(L["conditions"], item.conditions))
        if item.exceptions:
            out.append(_bullets(L["exceptions"], item.exceptions))
        elif item.no_known_exceptions:
            out.append(f"\n## {L['exceptions']}\n- {L['no_exceptions']}\n")
        if item.examples:
            out.append(f"\n## {L['examples']}\n| Đầu vào | Kết quả mong đợi |\n|---|---|")
            out.extend(f"| {e.given} | {e.expected} |" for e in item.examples)
            out.append("")
    elif isinstance(item, Feature):
        if item.goal:
            out.append(f"## {L['goal']}\n{_tag(item.goal)}\n")
        out.append(
            f"## {L['story']}\nLà **{item.role}**, tôi muốn **{item.want}**, "
            f"để **{item.benefit}**. [{item.story_claim.segment_id}]\n"
        )
        if item.scope_in or item.scope_out:
            out.append(f"## {L['scope']}")
            out.extend(f"- {L['scope_in']}: {s}" for s in item.scope_in)
            out.extend(f"- {L['scope_out']}: {s}" for s in item.scope_out)
            out.append("")
        out.append(f"## {L['acceptance']}\n")
        for ac in item.acceptance:
            out.append(f"### {ac.id}: {ac.title}")
            out.append(f"- rules: [{', '.join(ac.rules)}]")
            for i, g in enumerate(ac.given):
                out.append(f"- **{'Given' if i == 0 else 'And'}** {_tag(g)}")
            out.append(f"- **When** {_tag(ac.when)}")
            for i, th in enumerate(ac.then):
                out.append(f"- **{'Then' if i == 0 else 'And'}** {_tag(th)}")
            out.append("")
        if item.nfr:
            out.append(f"## {L['nfr']}")
            out.extend(f"- NFR-{n}: {_tag(x.text)}" for n, x in enumerate(item.nfr, 1))
            out.append("")
        if item.open_questions:
            out.append(f"## {L['open_q']}")
            out.extend(f"- {q}" for q in item.open_questions)
            out.append("")
    elif isinstance(item, TestCase):
        out.append(f"## {L['preconditions']}")
        out.extend(f"- {p}" for p in item.preconditions)
        out.append(f"\n## {L['steps']}")
        out.extend(f"{n}. {s}" for n, s in enumerate(item.steps, 1))
        out.append(f"\n## {L['expected']}")
        out.extend(f"- {e}" for e in item.expected)
        if item.data:
            out.append(f"\n## {L['test_data']}")
            out.extend(f"- {k}: {v}" for k, v in item.data.items())
        out.append("")
    elif isinstance(item, Question):
        out.append(f"## {L['question']}\n{_tag(item.question)}\n")
        if item.impact:
            out.append(f"## {L['impact']}\n{item.impact}\n")
        out.append(f"## {L['answer']}\n- Ai trả lời, ngày:\n- Nội dung:\n- Đã chuyển thành:\n")
    return "\n".join(out)


def render_item(
    item: Item, segments: dict[str, Segment], labels: dict[str, str] | None = None
) -> str:
    """Trả về nội dung file Markdown (frontmatter YAML + thân)."""
    L = labels or LABELS_VI
    fm = yaml.safe_dump(
        _frontmatter(item, segments),
        sort_keys=False,
        allow_unicode=True,
        width=1000,
        default_flow_style=False,
    )
    return f"---\n{fm}---\n\n# {item.title}\n\n{_body(item, L).strip()}\n"


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """Tách frontmatter YAML và thân từ nội dung file đã render."""
    if not text.startswith("---\n"):
        raise ValueError("thiếu frontmatter")
    end = text.find("\n---\n", 4)
    if end < 0:
        raise ValueError("frontmatter không đóng")
    data = yaml.safe_load(text[4:end]) or {}
    if not isinstance(data, dict):
        raise ValueError("frontmatter không phải mapping")
    return data, text[end + 5 :]
