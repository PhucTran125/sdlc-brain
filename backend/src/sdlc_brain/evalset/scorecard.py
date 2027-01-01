"""Bảng điểm chất lượng bản chuyển thể theo chuẩn thông dụng của dự án CNTT.

Chỉ dùng phép đo máy làm được, mỗi chỉ số gắn một chuẩn:
- User story: mẫu Connextra, INVEST (Cohn), Definition of Ready.
- Tiêu chí chấp nhận: Given/When/Then của BDD (Gherkin).
- Yêu cầu: ISO/IEC/IEEE 29148 (đơn nhất, rõ nghĩa, kiểm chứng được, truy vết được, đầy đủ).
- Test case: ISO/IEC/IEEE 29119-3, ISTQB (tiền điều kiện, bước, kết quả, truy vết, kỹ thuật).
Đây là chỉ báo thay cho đáp án chuẩn do BA viết; không thay thế được đáp án đó.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from ..core.models import AcceptanceCriterion, Feature, Item, Question, Rule, TestCase
from ..core.segment import Segment
from ..guard.config import GuardConfig
from ..guard.text_rules import ambiguous_terms

DEFAULT_TARGET = 0.9
HAS_VALUE = re.compile(r"\d|\b[A-Z][A-Z0-9_]{2,}\b|\"[^\"]+\"|\([^)]*\d[^)]*\)")
COMPOUND = re.compile(r"và/hoặc|;|\bđồng thời\b", re.IGNORECASE)
MIN_CONTENT = 12


@dataclass(frozen=True)
class Metric:
    id: str
    standard: str
    name: str
    passed: int
    total: int
    target: float = DEFAULT_TARGET

    @property
    def ratio(self) -> float | None:
        return None if self.total == 0 else self.passed / self.total

    @property
    def ok(self) -> bool | None:
        ratio = self.ratio
        return None if ratio is None else ratio >= self.target


def _count[T](items: list[T], check: Callable[[T], bool]) -> tuple[int, int]:
    return sum(1 for i in items if check(i)), len(items)


def _stories(items: list[Item]) -> list[Feature]:
    return [i for i in items if isinstance(i, Feature) and not i.backlog]


def _acs(items: list[Item]) -> list[tuple[Feature, AcceptanceCriterion]]:
    return [(f, ac) for f in _stories(items) for ac in f.acceptance]


def _tests(items: list[Item]) -> list[TestCase]:
    return [i for i in items if isinstance(i, TestCase)]


def _rules(items: list[Item]) -> list[Rule]:
    return [i for i in items if isinstance(i, Rule)]


def _story_complete(f: Feature) -> bool:
    return all(x.strip() for x in (f.role, f.want, f.benefit))


def _benefit_distinct(f: Feature) -> bool:
    return bool(f.benefit.strip()) and f.benefit.strip().casefold() != f.want.strip().casefold()


def _ac_text(ac: AcceptanceCriterion) -> str:
    return " ".join(c.text for c in [*ac.given, ac.when, *ac.then])


def _blocked_features(items: list[Item]) -> set[str]:
    blocked: set[str] = set()
    for q in items:
        if isinstance(q, Question) and q.blocking and q.state == "open":
            blocked.update(q.blocks)
    return blocked


def _tc_by_ac(items: list[Item]) -> dict[str, list[TestCase]]:
    out: dict[str, list[TestCase]] = {}
    for tc in _tests(items):
        for c in tc.covers:
            out.setdefault(c, []).append(tc)
    return out


def _metric(
    mid: str, std: str, name: str, pair: tuple[int, int], target: float = DEFAULT_TARGET
) -> Metric:
    return Metric(mid, std, name, pair[0], pair[1], target)


def _story_metrics(items: list[Item], cfg: GuardConfig) -> list[Metric]:
    stories = _stories(items)
    covered = _tc_by_ac(items)
    acs = _acs(items)
    blocked = _blocked_features(items)
    return [
        _metric(
            "US1", "Connextra", "Story đủ vai trò, việc, lợi ích", _count(stories, _story_complete)
        ),
        _metric(
            "US2",
            "INVEST-Valuable",
            "Lợi ích khác với việc muốn làm",
            _count(stories, _benefit_distinct),
        ),
        _metric(
            "US3",
            "INVEST-Small",
            "FEAT không quá số AC cho phép",
            _count(stories, lambda f: len(f.acceptance) <= cfg.max_acceptance_per_feature),
        ),
        _metric(
            "US4",
            "INVEST-Testable",
            "Mỗi AC có test case",
            _count(acs, lambda p: bool(p[1].id in covered)),
        ),
        _metric(
            "US5",
            "Definition of Ready",
            "FEAT không bị câu hỏi chặn",
            _count(stories, lambda f: f.id not in blocked and f.key not in blocked),
        ),
        _metric(
            "US6",
            "ISTQB",
            "FEAT có ít nhất một AC âm",
            _count(stories, lambda f: any(a.negative for a in f.acceptance)),
        ),
    ]


def _ac_metrics(items: list[Item]) -> list[Metric]:
    acs = _acs(items)
    return [
        _metric(
            "AC1",
            "BDD Gherkin",
            "AC đủ Given, When, Then",
            _count(acs, lambda p: bool(p[1].given and p[1].then and p[1].when.text.strip())),
        ),
        _metric(
            "AC2",
            "BDD Gherkin",
            "Then có giá trị cụ thể kiểm tra được",
            _count(acs, lambda p: any(HAS_VALUE.search(c.text) for c in p[1].then)),
        ),
        _metric(
            "AC3",
            "BDD Gherkin",
            "AC có dữ liệu cụ thể",
            _count(acs, lambda p: bool(HAS_VALUE.search(_ac_text(p[1])))),
            0.7,
        ),
    ]


def _rule_metrics(items: list[Item], cfg: GuardConfig) -> list[Metric]:
    rules = _rules(items)
    terms, allowed = cfg.ambiguity_terms(), cfg.ambiguity_allowed()
    return [
        _metric(
            "RQ1",
            "ISO 29148 singular",
            "RULE một mệnh đề",
            _count(rules, lambda r: not COMPOUND.search(r.statement.text)),
        ),
        _metric(
            "RQ2",
            "ISO 29148 unambiguous",
            "RULE không dùng từ mơ hồ",
            _count(
                rules,
                lambda r: not ambiguous_terms(r.statement.text, terms, allowed, r.statement.quote),
            ),
        ),
        _metric(
            "RQ3",
            "ISO 29148 verifiable",
            "RULE có giá trị hoặc ví dụ kiểm chứng được",
            _count(rules, lambda r: bool(HAS_VALUE.search(r.statement.text)) or bool(r.examples)),
            0.7,
        ),
        _metric(
            "RQ4",
            "ISO 29148 complete",
            "RULE nêu ngoại lệ hoặc ghi không có",
            _count(rules, lambda r: bool(r.exceptions) or r.no_known_exceptions),
            0.5,
        ),
    ]


def _claims_ok(items: list[Item]) -> tuple[int, int]:
    claims = [c for i in items for c in i.claims()]
    return sum(1 for c in claims if c.verified), len(claims)


def _test_metrics(items: list[Item]) -> list[Metric]:
    tests = _tests(items)
    ac_ids = {ac.id for _, ac in _acs(items)}
    techniques = {t.technique for t in tests}
    negative_acs = [ac for _, ac in _acs(items) if ac.negative]
    by_ac = _tc_by_ac(items)
    return [
        _metric(
            "TC1",
            "ISO 29119-3",
            "TC đủ tiền điều kiện, bước, kết quả mong đợi",
            _count(tests, lambda t: bool(t.preconditions and t.steps and t.expected)),
        ),
        _metric(
            "TC2",
            "ISO 29119-3 traceability",
            "TC trỏ tới AC có thật",
            _count(tests, lambda t: bool(t.covers) and all(c in ac_ids for c in t.covers)),
        ),
        _metric(
            "TC3",
            "ISTQB techniques",
            "Dùng từ hai kỹ thuật thiết kế test trở lên",
            (1 if len(techniques) >= 2 else 0, 1 if tests else 0),
        ),
        _metric(
            "TC4",
            "ISTQB negative testing",
            "AC âm có TC kỹ thuật negative",
            _count(
                negative_acs,
                lambda ac: any(t.technique == "negative" for t in by_ac.get(ac.id or "", [])),
            ),
        ),
    ]


def _coverage(items: list[Item], segments: dict[str, Segment]) -> Metric:
    cited = {c.segment_id for i in items for c in i.claims()}
    content = [
        s
        for s in segments.values()
        if s.kind != "heading" and len(s.text) >= MIN_CONTENT and not s.text.startswith("<img")
    ]
    return _metric(
        "CV1",
        "Phủ nguồn",
        "Đoạn nguồn có nội dung được trích",
        (sum(1 for s in content if s.id in cited), len(content)),
        0.6,
    )


def scorecard(items: list[Item], segments: dict[str, Segment], cfg: GuardConfig) -> list[Metric]:
    return [
        *_story_metrics(items, cfg),
        *_ac_metrics(items),
        *_rule_metrics(items, cfg),
        *_test_metrics(items),
        _metric("TR1", "Truy vết nguồn", "Claim có quote xác minh", _claims_ok(items), 1.0),
        _coverage(items, segments),
    ]


def scorecard_markdown(metrics: list[Metric]) -> str:
    rows = [
        "| Mã | Chuẩn | Chỉ số | Đạt | Tổng | Tỉ lệ | Ngưỡng | Kết quả |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for m in metrics:
        ratio = "n/a" if m.ratio is None else f"{m.ratio:.0%}"
        verdict = "n/a" if m.ok is None else ("đạt" if m.ok else "chưa đạt")
        cells = [m.id, m.standard, m.name, m.passed, m.total, ratio, f"{m.target:.0%}", verdict]
        rows.append("| " + " | ".join(str(c) for c in cells) + " |")
    scored = [m for m in metrics if m.ok is not None]
    passed = sum(1 for m in scored if m.ok)
    head = (
        f"## Bảng điểm theo chuẩn\n\nĐạt {passed}/{len(scored)} chỉ số. "
        "Chỉ báo máy đo, không thay đáp án chuẩn của BA.\n\n"
    )
    return head + "\n".join(rows) + "\n"


def scorecard_json(metrics: list[Metric]) -> list[dict[str, object]]:
    return [
        {
            "id": m.id,
            "standard": m.standard,
            "name": m.name,
            "passed": m.passed,
            "total": m.total,
            "ratio": m.ratio,
            "target": m.target,
            "ok": m.ok,
        }
        for m in metrics
    ]
