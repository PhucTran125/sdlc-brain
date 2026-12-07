"""Mô hình dữ liệu của 8 loại mục KB (TERM, ACT, PROC, ENT, RULE, FEAT+AC, TC, Q).

Ở giai đoạn trích xuất, mục tham chiếu nhau bằng `key` cục bộ; `assign_ids` đổi sang id thật.
Các trường `match` và `score` của Claim do code điền sau khi kiểm quote, LLM không điền.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from .ids import IdAllocator
from .quote import QuoteMatch, verify_quote
from .segment import Segment

Confidence = Literal["high", "medium", "low"]


class Claim(BaseModel):
    """Một câu trong mục KB, gắn với đoạn nguồn và trích dẫn nguyên văn."""

    text: str
    segment_id: str
    quote: str
    inferred: bool = False  # suy luận, không có trong nguồn: phải đánh dấu hoặc thành Q
    match: Literal["exact", "fuzzy", "none", "too_short"] | None = None
    score: float | None = None

    @property
    def verified(self) -> bool:
        return self.match in ("exact", "fuzzy")


class _Base(BaseModel):
    key: str  # khóa cục bộ trong một lần trích xuất
    id: str | None = None  # do code cấp
    title: str
    status: Literal["draft"] = "draft"
    owner: str | None = None
    related: list[str] = []
    confidence: Confidence = "medium"
    open_questions: list[str] = []


class Term(_Base):
    type: Literal["TERM"] = "TERM"
    definition: Claim
    aliases: list[str] = []
    examples: list[Claim] = []


class Actor(_Base):
    type: Literal["ACT"] = "ACT"
    description: Claim
    can: list[Claim] = []
    cannot: list[Claim] = []
    external_system: bool = False


class ProcStep(BaseModel):
    actor: str
    action: Claim
    result: str | None = None
    exception: Claim | None = None


class Process(_Base):
    type: Literal["PROC"] = "PROC"
    variant: Literal["as_is", "to_be"] = "to_be"
    steps: list[ProcStep]


class Transition(BaseModel):
    from_state: str
    to_state: str
    by: str | None = None
    condition: Claim | None = None


class Entity(_Base):
    type: Literal["ENT"] = "ENT"
    description: Claim
    attributes: list[Claim] = []
    states: list[str] = []
    transitions: list[Transition] = []


class RuleExample(BaseModel):
    given: str
    expected: str
    claim: Claim | None = None


class Rule(_Base):
    type: Literal["RULE"] = "RULE"
    statement: Claim
    conditions: list[Claim] = []
    exceptions: list[Claim] = []
    no_known_exceptions: bool = False
    examples: list[RuleExample] = []
    effective_from: str | None = None  # ISO 8601
    effective_to: str | None = None
    supersedes: list[str] = []


class AcceptanceCriterion(BaseModel):
    id: str | None = None
    title: str
    rules: list[str] = []  # key hoặc id của RULE
    given: list[Claim]
    when: Claim
    then: list[Claim]
    negative: bool = False  # AC âm: lỗi, thiếu quyền, dữ liệu sai


class NonFunctional(BaseModel):
    text: Claim
    measurable: str | None = None


class Feature(_Base):
    type: Literal["FEAT"] = "FEAT"
    priority: Literal["must", "should", "could", "wont"] | None = None
    goal: Claim | None = None
    role: str
    want: str
    benefit: str
    story_claim: Claim
    actors: list[str] = []
    rules: list[str] = []
    scope_in: list[str] = []
    scope_out: list[str] = []
    acceptance: list[AcceptanceCriterion] = []
    nfr: list[NonFunctional] = []


class TestCase(_Base):
    __test__ = False  # không cho pytest nhầm là lớp test
    type: Literal["TC"] = "TC"
    covers: list[str]  # key hoặc id của AC
    kind: Literal["auto", "manual", "complex"] = "auto"
    level: Literal["unit", "api", "e2e", "manual"] = "api"
    technique: Literal["equivalence", "boundary", "negative", "state-transition"] = "equivalence"
    priority: Literal["high", "medium", "low"] = "medium"
    preconditions: list[str] = []
    steps: list[str] = []
    expected: list[str] = []
    data: dict[str, str] = {}


class Question(_Base):
    type: Literal["Q"] = "Q"
    question: Claim
    asked_to: str | None = None
    due: str | None = None
    blocking: bool = False
    blocks: list[str] = []
    impact: str | None = None
    state: Literal["open", "answered", "dropped"] = "open"


Item = Annotated[
    Term | Actor | Process | Entity | Rule | Feature | TestCase | Question,
    Field(discriminator="type"),
]


class ExtractionResult(BaseModel):
    items: list[Item]


def iter_claims(item: Item) -> list[Claim]:
    """Mọi Claim trong một mục, theo thứ tự xuất hiện."""
    out: list[Claim] = []

    def add(*cs: Claim | None) -> None:
        out.extend(c for c in cs if c is not None)

    if isinstance(item, Term):
        add(item.definition, *item.examples)
    elif isinstance(item, Actor):
        add(item.description, *item.can, *item.cannot)
    elif isinstance(item, Process):
        for s in item.steps:
            add(s.action, s.exception)
    elif isinstance(item, Entity):
        add(item.description, *item.attributes)
        for t in item.transitions:
            add(t.condition)
    elif isinstance(item, Rule):
        add(item.statement, *item.conditions, *item.exceptions)
        for e in item.examples:
            add(e.claim)
    elif isinstance(item, Feature):
        add(item.story_claim, item.goal)
        for ac in item.acceptance:
            add(*ac.given, ac.when, *ac.then)
        for n in item.nfr:
            add(n.text)
    elif isinstance(item, Question):
        add(item.question)
    return out


def verify_claims(items: list[Item], segments: dict[str, Segment]) -> list[QuoteMatch]:
    """Kiểm quote của mọi Claim trong `items`, ghi `match`/`score` vào từng Claim.

    Quote chỉ được tính khi nằm trong đúng đoạn mà Claim khai báo. Trả về danh sách kết quả.
    """
    results: list[QuoteMatch] = []
    for item in items:
        for claim in iter_claims(item):
            seg = segments.get(claim.segment_id)
            res = QuoteMatch("none", 0.0) if seg is None else verify_quote(claim.quote, seg.text)
            claim.match = res.kind
            claim.score = res.score
            results.append(res)
    return results


def assign_ids(items: list[Item], allocator: IdAllocator) -> list[str]:
    """Cấp id cho mục và AC, rồi đổi mọi tham chiếu theo `key` sang id.

    Trả về danh sách tham chiếu không giải được (để guard báo S04).
    """
    keymap: dict[str, str] = {}
    for item in items:
        item.id = allocator.allocate(item.type, item.title)
        keymap[item.key] = item.id
        if isinstance(item, Feature):
            for n, ac in enumerate(item.acceptance, start=1):
                ac.id = allocator.ac_id(item.id, n)
                keymap[f"{item.key}#{n}"] = ac.id

    unresolved: list[str] = []

    def fix(refs: list[str]) -> list[str]:
        out = []
        for r in refs:
            if r in keymap:
                out.append(keymap[r])
            elif r in keymap.values():
                out.append(r)
            else:
                unresolved.append(r)
                out.append(r)
        return out

    for item in items:
        item.related = fix(item.related)
        item.open_questions = fix(item.open_questions)
        if isinstance(item, Rule):
            item.supersedes = fix(item.supersedes)
        elif isinstance(item, Feature):
            item.actors = fix(item.actors)
            item.rules = fix(item.rules)
            for ac in item.acceptance:
                ac.rules = fix(ac.rules)
        elif isinstance(item, TestCase):
            item.covers = fix(item.covers)
        elif isinstance(item, Question):
            item.blocks = fix(item.blocks)
    return unresolved
