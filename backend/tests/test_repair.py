import json
from pathlib import Path

import pytest

from sdlc_brain.core.models import Question
from sdlc_brain.core.segment import segment_text
from sdlc_brain.extract import Extractor
from sdlc_brain.extract.repair import Answer, plan_targets
from sdlc_brain.guard import GuardConfig
from sdlc_brain.llm import Request
from sdlc_brain.llm.fake import FakeProvider
from sdlc_brain.pipeline.steps import Inputs, first_round, next_round, run_pipeline

SAMPLES = Path(__file__).parents[2] / "samples" / "synthetic"
BAD_QUOTE = "khách hợp đồng khung không cần duyệt"


@pytest.fixture
def entries():
    return json.loads((SAMPLES / "replay.json").read_text(encoding="utf-8"))


@pytest.fixture
def segments():
    return segment_text("intake.md", (SAMPLES / "intake.md").read_text(encoding="utf-8"))


def scripted(entries, repaired_rule):
    seen: list[Request] = []

    def respond(request: Request) -> str:
        seen.append(request)
        if "lượt SỬA" in request.user:
            return json.dumps({"items": repaired_rule if "Loại mục: RULE" in request.user else []})
        for entry in entries:
            if entry["when"] in request.user:
                reply = json.loads(json.dumps(entry["response"]))
                if "loại RULE" in entry["when"]:
                    reply["items"][0]["statement"]["quote"] = BAD_QUOTE
                return json.dumps(reply, ensure_ascii=False)
        raise AssertionError(request.user)

    return FakeProvider(respond), seen


def good_rule(entries):
    rule = next(e for e in entries if "loại RULE" in e["when"])
    fixed = json.loads(json.dumps(rule["response"]["items"][0]))
    fixed["open_questions"] = ["Q-0001"]
    return [fixed]


def make_inputs(provider, segments):
    return Inputs(segments, {"intake.md": 3}, Extractor(provider), GuardConfig())


def test_round_one_fails_then_repair_passes(entries, segments):
    provider, seen = scripted(entries, good_rule(entries))
    result = run_pipeline(segments, {"intake.md": 3}, Extractor(provider), GuardConfig())
    assert result.verdict in {"PASS", "PASS_WITH_WARNINGS"}
    assert result.round_no == 2
    assert not [f for f in result.findings if f.severity == "blocker"]
    repair_calls = [r for r in seen if "lượt SỬA" in r.user]
    assert repair_calls and any("T06" in r.user for r in repair_calls)


def test_repair_keeps_existing_ids_stable(entries, segments):
    provider, _ = scripted(entries, good_rule(entries))
    inputs = make_inputs(provider, segments)
    first = first_round(inputs)
    before = {i.title: i.id for i in first.items}
    second = next_round(first, inputs)
    after = {i.title: i.id for i in second.items}
    assert all(after[title] == ident for title, ident in before.items())
    assert len(set(after.values())) == len(after)


def test_stalled_repair_escalates_without_third_round(entries, segments):
    provider, seen = scripted(entries, [])
    result = run_pipeline(segments, {"intake.md": 3}, Extractor(provider), GuardConfig())
    assert result.verdict == "ESCALATED" and result.round_no == 2
    assert len([r for r in seen if "lượt SỬA" in r.user]) >= 1


def test_answer_marks_question_and_targets_blocked_items(entries, segments):
    provider, seen = scripted(entries, good_rule(entries))
    inputs = make_inputs(provider, segments)
    first = next_round(first_round(inputs), inputs)
    question = next(i for i in first.items if isinstance(i, Question))
    seg = segments[-1]
    answer = Answer(question.id or "", "Tính trước thuế", seg.id)
    plan = plan_targets(first.items, [], [answer.question_id])
    assert any(question.blocks and ref in ids for ids in plan.values() for ref in question.blocks)
    second = next_round(first, inputs, [answer])
    marked = next(i for i in second.items if isinstance(i, Question))
    assert marked.state == "answered" and not marked.blocking
    assert any("Trả lời cho" in r.user for r in seen)
