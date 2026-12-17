"""Sinh file Markdown + YAML từ mô hình. Chạy bằng code nên luôn đúng template,
không phụ thuộc LLM."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import yaml

from .models import (
    AcceptanceCriterion,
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
    Transition,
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
        if item.kind == "technical":
            fm["rule_kind"] = item.kind
        fm["effective_from"] = item.effective_from
        fm["effective_to"] = item.effective_to
        if item.supersedes:
            fm["supersedes"] = item.supersedes
    if isinstance(item, Feature):
        fm["priority"] = item.priority
        if item.backlog:
            fm["backlog"] = True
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


def _body_term(item: Term, L: dict[str, str]) -> list[str]:
    return [
        f"## {L['definition']}\n{_tag(item.definition)}\n",
        _bullets(L["examples"], item.examples),
    ]


def _body_actor(item: Actor, L: dict[str, str]) -> list[str]:
    return [
        f"## {L['description']}\n{_tag(item.description)}\n",
        _bullets(L["can"], item.can),
        _bullets(L["cannot"], item.cannot),
    ]


def _body_process(item: Process, L: dict[str, str]) -> list[str]:
    out = [f"## {L['steps']} ({item.variant})\n"]
    for n, step in enumerate(item.steps, 1):
        line = f"{n}. **{step.actor}**: {_tag(step.action)}"
        out.append(line + (f" → {step.result}" if step.result else ""))
        if step.exception:
            out.append(f"   - {L['exceptions']}: {_tag(step.exception)}")
    return [*out, ""]


def _transition_line(t: Transition) -> str:
    extra = f" ({_tag(t.condition)})" if t.condition else ""
    by = f" bởi {t.by}" if t.by else ""
    return f"- {t.from_state} → {t.to_state}{by}{extra}"


def _body_entity(item: Entity, L: dict[str, str]) -> list[str]:
    out = [
        f"## {L['description']}\n{_tag(item.description)}\n",
        _bullets(L["attributes"], item.attributes),
    ]
    if item.states:
        out.append(f"\n## {L['states']}\n" + ", ".join(item.states) + "\n")
    if item.transitions:
        out.append(f"\n## {L['transitions']}")
        out.extend(_transition_line(t) for t in item.transitions)
        out.append("")
    return out


def _rule_exceptions(item: Rule, L: dict[str, str]) -> str:
    if item.exceptions:
        return _bullets(L["exceptions"], item.exceptions)
    if item.no_known_exceptions:
        return f"\n## {L['exceptions']}\n- {L['no_exceptions']}\n"
    return ""


def _body_rule(item: Rule, L: dict[str, str]) -> list[str]:
    out = [
        f"## {L['statement']}\n{_tag(item.statement)}\n",
        _bullets(L["conditions"], item.conditions),
        _rule_exceptions(item, L),
    ]
    if item.examples:
        out.append(f"\n## {L['examples']}\n| Đầu vào | Kết quả mong đợi |\n|---|---|")
        out.extend(f"| {e.given} | {e.expected} |" for e in item.examples)
        out.append("")
    return out


def _ac_lines(ac: AcceptanceCriterion) -> list[str]:
    out = [f"### {ac.id}: {ac.title}", f"- rules: [{', '.join(ac.rules)}]"]
    out.extend(f"- **{'Given' if i == 0 else 'And'}** {_tag(g)}" for i, g in enumerate(ac.given))
    out.append(f"- **When** {_tag(ac.when)}")
    out.extend(f"- **{'Then' if i == 0 else 'And'}** {_tag(x)}" for i, x in enumerate(ac.then))
    return [*out, ""]


def _feature_head(item: Feature, L: dict[str, str]) -> list[str]:
    out = []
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
    return out


def _body_feature(item: Feature, L: dict[str, str]) -> list[str]:
    out = [*_feature_head(item, L), f"## {L['acceptance']}\n"]
    if item.backlog and not item.acceptance:
        out.append("Chưa có tiêu chí chấp nhận (backlog): nguồn mới liệt kê tính năng.\n")
    for ac in item.acceptance:
        out.extend(_ac_lines(ac))
    if item.nfr:
        out.append(f"## {L['nfr']}")
        out.extend(f"- NFR-{n}: {_tag(x.text)}" for n, x in enumerate(item.nfr, 1))
        out.append("")
    if item.open_questions:
        out.append(f"## {L['open_q']}")
        out.extend(f"- {q}" for q in item.open_questions)
        out.append("")
    return out


def _body_testcase(item: TestCase, L: dict[str, str]) -> list[str]:
    out = [f"## {L['preconditions']}", *(f"- {p}" for p in item.preconditions)]
    out += [f"\n## {L['steps']}", *(f"{n}. {s}" for n, s in enumerate(item.steps, 1))]
    out += [f"\n## {L['expected']}", *(f"- {e}" for e in item.expected)]
    if item.data:
        out += [f"\n## {L['test_data']}", *(f"- {k}: {v}" for k, v in item.data.items())]
    return [*out, ""]


def _body_question(item: Question, L: dict[str, str]) -> list[str]:
    out = [f"## {L['question']}\n{_tag(item.question)}\n"]
    if item.impact:
        out.append(f"## {L['impact']}\n{item.impact}\n")
    out.append(f"## {L['answer']}\n- Ai trả lời, ngày:\n- Nội dung:\n- Đã chuyển thành:\n")
    return out


_BODIES: dict[str, Callable[[Any, dict[str, str]], list[str]]] = {
    "TERM": _body_term,
    "ACT": _body_actor,
    "PROC": _body_process,
    "ENT": _body_entity,
    "RULE": _body_rule,
    "FEAT": _body_feature,
    "TC": _body_testcase,
    "Q": _body_question,
}


def _body(item: Item, L: dict[str, str]) -> str:
    return "\n".join(_BODIES[item.type](item, L))


def render_item(
    item: Item, segments: dict[str, Segment], labels: dict[str, str] | None = None
) -> str:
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
    if not text.startswith("---\n"):
        raise ValueError("thiếu frontmatter")
    end = text.find("\n---\n", 4)
    if end < 0:
        raise ValueError("frontmatter không đóng")
    data = yaml.safe_load(text[4:end]) or {}
    if not isinstance(data, dict):
        raise ValueError("frontmatter không phải mapping")
    return data, text[end + 5 :]
