import json
import re

import pytest

from sdlc_brain.core.models import Feature, Question, Rule
from sdlc_brain.core.segment import segment_text
from sdlc_brain.extract import ExtractConfig, Extractor
from sdlc_brain.extract.batches import batch_schema
from sdlc_brain.extract.postprocess import dedupe, sanitize
from sdlc_brain.extract.run import chunk_segments
from sdlc_brain.llm import FakeProvider, Profile

RAW = """# Quy tắc

- [R] Đơn trên 5 triệu thì phải trưởng phòng duyệt
- [?] "trên 5 triệu" tính trước hay sau thuế?
- Trưởng phòng duyệt được ngay trên điện thoại
"""


def seg_id(segs, needle):
    return next(s.id for s in segs if needle in s.text)


def claim(segs, needle, quote, text=None):
    return {"text": text or quote, "segment_id": seg_id(segs, needle), "quote": quote}


def scripted(segs, *, fabricate=False):
    rule_quote = "Đơn trên 5 triệu thì phải trưởng phòng duyệt"
    batches = {
        "RULE": [
            {
                "key": "r1",
                "title": "Đơn trên 5 triệu cần trưởng phòng duyệt",
                "statement": claim(segs, "[R]", rule_quote),
                "no_known_exceptions": True,
                "open_questions": ["q1"],
            },
            {
                "key": "r2",
                "title": "đơn trên 5 triệu cần trưởng phòng duyệt",
                "statement": claim(segs, "[R]", rule_quote),
            },
        ],
        "Q": [
            {
                "key": "q1",
                "title": "Ngưỡng tính trước hay sau thuế",
                "question": claim(segs, "[?]", "tính trước hay sau thuế"),
                "blocks": ["r1"],
            }
        ],
        "FEAT": [
            {
                "key": "f1",
                "title": "Duyệt đơn giá trị cao",
                "role": "trưởng phòng",
                "want": "duyệt đơn",
                "benefit": "đơn lớn không bị chậm",
                "story_claim": claim(
                    segs, "điện thoại", "Trưởng phòng duyệt được ngay trên điện thoại"
                ),
                "rules": ["r1"],
                "acceptance": [
                    {
                        "title": "Duyệt thành công",
                        "rules": ["r1"],
                        "given": [claim(segs, "[R]", rule_quote)],
                        "when": claim(segs, "điện thoại", "Trưởng phòng duyệt được ngay"),
                        "then": [claim(segs, "điện thoại", "duyệt được ngay trên điện thoại")],
                    }
                ],
            }
        ],
        "TC": [{"key": "t1", "title": "Duyệt đơn", "covers": ["f1#1"], "steps": ["Bấm Duyệt"]}],
    }
    if fabricate:
        batches["RULE"].append(
            {
                "key": "r3",
                "title": "Khách hợp đồng khung không cần duyệt",
                "statement": claim(segs, "[R]", "đơn của khách hợp đồng khung thì không cần duyệt"),
            }
        )

    def respond(request):
        kind = re.search(r"loại (\w+)", request.user).group(1)
        return json.dumps({"items": batches.get(kind, [])}, ensure_ascii=False)

    return respond


@pytest.fixture
def segs():
    return segment_text("raw/intake.md", RAW)


def test_full_extraction_with_fake_provider(segs):
    provider = FakeProvider(scripted(segs))
    out = Extractor(provider).run(segs, {"raw/intake.md": 3})
    types = sorted(i.type for i in out.items)
    assert types == ["FEAT", "Q", "RULE", "TC"]
    assert out.calls == 8
    assert any(r.reason == "duplicate" for r in out.rejections)
    rule = next(i for i in out.items if isinstance(i, Rule))
    assert rule.statement.match == "exact"


def test_references_use_keys_after_dedupe(segs):
    out = Extractor(FakeProvider(scripted(segs))).run(segs, {"raw/intake.md": 3})
    feat = next(i for i in out.items if isinstance(i, Feature))
    assert feat.rules == ["r1"] and feat.acceptance[0].rules == ["r1"]
    q = next(i for i in out.items if isinstance(i, Question))
    assert q.blocks == ["r1"]


def test_fabricated_quote_is_rejected_not_kept(segs):
    out = Extractor(FakeProvider(scripted(segs, fabricate=True))).run(segs, {"raw/intake.md": 3})
    assert all(i.key != "r3" for i in out.items)
    reasons = {(r.item_key, r.reason) for r in out.rejections}
    assert ("r3", "claim_unverified") in reasons and ("r3", "item_dropped") in reasons


def test_prompt_marks_document_as_data_and_ranks(segs):
    provider = FakeProvider(scripted(segs))
    Extractor(provider).run(segs, {"raw/intake.md": 2})
    first = provider.calls[0]
    assert "<tai_lieu>" in first.cache_prefix and "hạng 2" in first.cache_prefix
    assert "DỮ LIỆU" in first.system and first.schema_["additionalProperties"] is False


def test_later_phase_receives_known_keys(segs):
    provider = FakeProvider(scripted(segs))
    Extractor(provider).run(segs, {})
    feat_call = next(c for c in provider.calls if "loại FEAT" in c.user)
    assert "r1 (RULE)" in feat_call.user and "q1 (Q)" in feat_call.user


def test_invalid_json_is_repaired_in_call(segs):
    responder = scripted(segs)
    state = {"bad": 1}

    def flaky(request):
        if "loại TERM" in request.user and state["bad"]:
            state["bad"] -= 1
            return "không phải json"
        return responder(request)

    out = Extractor(FakeProvider(flaky)).run(segs, {})
    assert out.repairs == 1


def test_schema_hides_code_fields_and_is_flat():
    schema = batch_schema("RULE")
    text = json.dumps(schema)
    assert "$ref" not in text and '"match"' not in text and '"score"' not in text
    props = schema["properties"]["items"]["items"]["properties"]
    assert "id" not in props and "status" not in props and "key" in props


def test_chunking_keeps_order_and_bounds_size():
    text = "\n".join(
        f"# Phần {i}\n\n" + "\n".join(f"- dòng {j} " + "x" * 50 for j in range(5)) for i in range(4)
    )
    segs = segment_text("raw/a.md", text)
    chunks = chunk_segments(segs, budget_chars=700)
    assert len(chunks) > 1
    assert [s.id for c in chunks for s in c] == [s.id for s in segs]
    assert all(sum(len(x.text) + 40 for x in c) <= 700 * 1.25 + 100 for c in chunks)


def test_multi_chunk_prefixes_keys():
    text = "\n".join(
        f"# Phần {i}\n\n- [R] Quy tắc số {i} phải được áp dụng ngay hôm nay\n" for i in range(3)
    )
    segs = segment_text("raw/a.md", text)

    def respond(request):
        if "loại RULE" not in request.user:
            return '{"items": []}'
        sid = re.findall(
            r"\[(S-\d+)\] \(hạng \d; raw/a.md; Phần (\d)\) \[R\]", request.cache_prefix
        )
        items = [
            {
                "key": "r1",
                "title": f"Quy tắc {n}",
                "statement": {
                    "text": f"Quy tắc số {n}",
                    "segment_id": s,
                    "quote": f"Quy tắc số {n} phải được áp dụng ngay hôm nay",
                },
            }
            for s, n in sid
        ]
        return json.dumps({"items": items}, ensure_ascii=False)

    provider = FakeProvider(
        respond,
        Profile(
            name="small",
            adapter="fake",
            model="f",
            data_leaves_premises=False,
            capabilities={"context_tokens": 30},
        ),
    )
    out = Extractor(provider, ExtractConfig(context_fraction=1.0)).run(segs, {})
    keys = sorted(i.key for i in out.items)
    assert len(keys) == 3 and len(set(keys)) == 3 and all("." in k for k in keys)


def test_dedupe_prefers_higher_ranked_source():
    a = segment_text("raw/a.md", "- Quy tắc duyệt đơn trên năm triệu đồng\n", start=1)
    b = segment_text("raw/b.yaml", "- Quy tắc duyệt đơn trên năm triệu đồng\n", start=2)
    by_id = {s.id: s for s in a + b}

    def rule(key, seg):
        return Rule.model_validate(
            {
                "key": key,
                "title": "Duyệt đơn lớn",
                "statement": {"text": "x", "segment_id": seg.id, "quote": seg.text},
            }
        )

    items, _ = sanitize([rule("lo", a[0]), rule("hi", b[0])], by_id)
    kept, rej = dedupe(items, by_id, {"raw/a.md": 3, "raw/b.yaml": 2})
    assert [i.key for i in kept] == ["hi"] and rej[0].text == "hi"
