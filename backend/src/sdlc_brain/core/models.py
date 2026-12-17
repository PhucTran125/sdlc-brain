"""Mô hình dữ liệu của 8 loại mục KB (TERM, ACT, PROC, ENT, RULE, FEAT+AC, TC, Q).

Ở giai đoạn trích xuất, mục tham chiếu nhau bằng `key` cục bộ; `assign_ids` đổi sang id thật.
Các trường `match` và `score` của Claim do code điền sau khi kiểm quote, LLM không điền.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from .ids import IdAllocator
from .quote import QuoteMatch, verify_quote
from .segment import Segment

Remap = Callable[[list[str]], list[str]]
Confidence = Literal["high", "medium", "low"]


class Claim(BaseModel):
    text: str
    segment_id: str
    quote: str
    inferred: bool = False
    match: Literal["exact", "fuzzy", "none", "too_short"] | None = None
    score: float | None = None

    @property
    def verified(self) -> bool:
        return self.match in ("exact", "fuzzy")


class _Base(BaseModel):
    key: str
    id: str | None = None
    title: str
    status: Literal["draft"] = "draft"
    owner: str | None = None
    related: list[str] = []
    confidence: Confidence = "medium"
    open_questions: list[str] = []

    def claims(self) -> list[Claim]:
        raise NotImplementedError

    def remap(self, fix: Remap) -> None:
        self.related = fix(self.related)
        self.open_questions = fix(self.open_questions)


class Term(_Base):
    type: Literal["TERM"] = "TERM"
    definition: Claim
    aliases: list[str] = []
    examples: list[Claim] = []

    def claims(self) -> list[Claim]:
        return [self.definition, *self.examples]


class Actor(_Base):
    type: Literal["ACT"] = "ACT"
    description: Claim
    can: list[Claim] = []
    cannot: list[Claim] = []
    external_system: bool = False

    def claims(self) -> list[Claim]:
        return [self.description, *self.can, *self.cannot]


class ProcStep(BaseModel):
    actor: str
    action: Claim
    result: str | None = None
    exception: Claim | None = None


class Process(_Base):
    type: Literal["PROC"] = "PROC"
    variant: Literal["as_is", "to_be"] = "to_be"
    steps: list[ProcStep]

    def claims(self) -> list[Claim]:
        out: list[Claim] = []
        for step in self.steps:
            out.append(step.action)
            if step.exception:
                out.append(step.exception)
        return out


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

    def claims(self) -> list[Claim]:
        conditions = [t.condition for t in self.transitions if t.condition]
        return [self.description, *self.attributes, *conditions]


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
    kind: Literal["business", "technical"] = "business"
    examples: list[RuleExample] = []
    effective_from: str | None = None
    effective_to: str | None = None
    supersedes: list[str] = []

    def claims(self) -> list[Claim]:
        examples = [e.claim for e in self.examples if e.claim]
        return [self.statement, *self.conditions, *self.exceptions, *examples]

    def remap(self, fix: Remap) -> None:
        super().remap(fix)
        self.supersedes = fix(self.supersedes)


class AcceptanceCriterion(BaseModel):
    id: str | None = None
    title: str
    rules: list[str] = []
    given: list[Claim]
    when: Claim
    then: list[Claim]
    negative: bool = False


class NonFunctional(BaseModel):
    text: Claim
    measurable: str | None = None


class Feature(_Base):
    type: Literal["FEAT"] = "FEAT"
    priority: Literal["must", "should", "could", "wont"] | None = None
    backlog: bool = False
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

    def claims(self) -> list[Claim]:
        out = [self.story_claim]
        if self.goal:
            out.append(self.goal)
        for ac in self.acceptance:
            out.extend([*ac.given, ac.when, *ac.then])
        out.extend(n.text for n in self.nfr)
        return out

    def remap(self, fix: Remap) -> None:
        super().remap(fix)
        self.actors = fix(self.actors)
        self.rules = fix(self.rules)
        for ac in self.acceptance:
            ac.rules = fix(ac.rules)


class TestCase(_Base):
    __test__ = False
    type: Literal["TC"] = "TC"
    covers: list[str]
    kind: Literal["auto", "manual", "complex"] = "auto"
    level: Literal["unit", "api", "e2e", "manual"] = "api"
    technique: Literal["equivalence", "boundary", "negative", "state-transition"] = "equivalence"
    priority: Literal["high", "medium", "low"] = "medium"
    preconditions: list[str] = []
    steps: list[str] = []
    expected: list[str] = []
    data: dict[str, str] = {}

    def claims(self) -> list[Claim]:
        return []

    def remap(self, fix: Remap) -> None:
        super().remap(fix)
        self.covers = fix(self.covers)


class Question(_Base):
    type: Literal["Q"] = "Q"
    question: Claim
    asked_to: str | None = None
    due: str | None = None
    blocking: bool = False
    blocks: list[str] = []
    impact: str | None = None
    state: Literal["open", "answered", "dropped"] = "open"

    def claims(self) -> list[Claim]:
        return [self.question]

    def remap(self, fix: Remap) -> None:
        super().remap(fix)
        self.blocks = fix(self.blocks)


Item = Annotated[
    Term | Actor | Process | Entity | Rule | Feature | TestCase | Question,
    Field(discriminator="type"),
]


class ExtractionResult(BaseModel):
    items: list[Item]


def iter_claims(item: Item) -> list[Claim]:
    return item.claims()


def verify_claims(items: list[Item], segments: dict[str, Segment]) -> list[QuoteMatch]:
    results: list[QuoteMatch] = []
    for item in items:
        for claim in item.claims():
            seg = segments.get(claim.segment_id)
            res = QuoteMatch("none", 0.0) if seg is None else verify_quote(claim.quote, seg.text)
            claim.match = res.kind
            claim.score = res.score
            results.append(res)
    return results


def _key_map(items: list[Item], allocator: IdAllocator) -> dict[str, str]:
    keymap: dict[str, str] = {}
    for item in items:
        if item.id is None:
            item.id = allocator.allocate(item.type, item.title)
        keymap[item.key] = item.id
        keymap[item.id] = item.id
        if isinstance(item, Feature):
            for n, ac in enumerate(item.acceptance, start=1):
                if ac.id is None:
                    ac.id = allocator.ac_id(item.id, n)
                keymap[f"{item.key}#{n}"] = ac.id
                keymap[ac.id] = ac.id
    return keymap


def pin_keys(items: list[Item]) -> None:
    for item in items:
        if item.id:
            item.key = item.id


def assign_ids(items: list[Item], allocator: IdAllocator) -> list[str]:
    keymap = _key_map(items, allocator)
    known = set(keymap.values())
    unresolved: list[str] = []

    def fix(refs: list[str]) -> list[str]:
        out = []
        for ref in refs:
            if ref in keymap:
                out.append(keymap[ref])
                continue
            if ref not in known:
                unresolved.append(ref)
            out.append(ref)
        return out

    for item in items:
        item.remap(fix)
    return unresolved
