import json

import pytest

from sdlc_brain.agent.consolidate import (
    Closing,
    Merge,
    apply_merge,
    catalogues,
    closing_reasons,
    home,
    link_lists,
    loose_rules,
    merge_reasons,
    needs_more,
)
from sdlc_brain.agent.work import MAX_REPLY_CHARS, MAX_TRIES, WorkSession
from sdlc_brain.core.models import Feature, Question, Rule, TestCase
from sdlc_brain.guard import load_guard_config
from sdlc_brain.ingest import read_bytes

OLD = """# Danh sách
- Người dùng gửi đánh giá cho yêu cầu đã đóng
- Cho sửa đánh giá trong một số ngày
- Hạn mở lại yêu cầu là bao lâu thì chưa rõ
"""
NEW = """# Đặc tả
## Đánh giá
### Luồng chính
- Người dùng chọn số sao rồi bấm gửi đánh giá
- Hệ thống lưu đánh giá và báo người xử lý
### Luồng lỗi
- Thiếu nhận xét thì báo lỗi cho người dùng
## Mở lại
- Chỉ mở lại được trong 7 ngày kể từ khi đóng
- Cho sửa đánh giá trong 3 ngày kể từ khi gửi
"""


def segments(old=OLD, new=NEW):
    first = read_bytes("md", "cu.md", old.encode(), start=1)
    return [*first, *read_bytes("md", "moi.md", new.encode(), start=len(first) + 1)]


def where(segs, words):
    return next(s for s in segs if words in s.text)


def claim(segs, words, text=None):
    seg = where(segs, words)
    return {"text": text or seg.text, "segment_id": seg.id, "quote": seg.text}


def rule(segs, key, words, text=None):
    return {
        "key": key,
        "type": "RULE",
        "title": f"Quy tắc {key}",
        "statement": claim(segs, words, text),
    }


def criterion(segs, title, words, negative=False):
    said = claim(segs, words)
    return {"title": title, "given": [said], "when": said, "then": [said], "negative": negative}


def feature(segs, key, title, words, criteria=(), **more):
    return {
        "key": key,
        "type": "FEAT",
        "title": title,
        "role": "người dùng",
        "want": "gửi đánh giá",
        "benefit": "phản ánh chất lượng",
        "story_claim": claim(segs, words),
        "acceptance": list(criteria),
        **more,
    }


def check(key, covers):
    filled = {"preconditions": ["a"], "steps": ["b"], "expected": ["c"]}
    return {"key": key, "type": "TC", "title": f"Thử {key}", "covers": covers, **filled}


def question(segs, key, words, blocking=True):
    return {
        "key": key,
        "type": "Q",
        "title": f"Hỏi {key}",
        "question": claim(segs, words),
        "blocking": blocking,
    }


RANKS = {"cu.md": 3, "moi.md": 4}


@pytest.fixture
def segs():
    return segments()


def test_merging_features_keeps_every_criterion_and_moves_the_tests(segs):
    kept = Feature(**feature(segs, "f1", "Đánh giá", "chọn số sao", rules=["r1"]))
    kept.acceptance = Feature(
        **feature(segs, "x", "x", "chọn số sao", [criterion(segs, "Gửi", "chọn số sao")])
    ).acceptance
    lost = Feature(
        **feature(
            segs,
            "f2",
            "Gửi đánh giá",
            "gửi đánh giá cho",
            [criterion(segs, "gửi", "lưu đánh giá"), criterion(segs, "Thiếu", "Thiếu nhận xét")],
            rules=["r1", "r2"],
            backlog=True,
        )
    )
    tests = [TestCase(**check("t1", ["f2#1"])), TestCase(**check("t2", ["f2#2", "f1#1"]))]
    left = apply_merge([kept, lost, *tests], Merge(giu="f1", bo=["f2"]))
    assert [i.key for i in left] == ["f1", "t1", "t2"]
    assert [a.title for a in kept.acceptance] == ["Gửi", "Thiếu"]
    assert kept.rules == ["r1", "r2"] and kept.backlog is False
    assert tests[0].covers == ["f1#1"] and tests[1].covers == ["f1#2", "f1#1"]


def test_merging_rules_moves_references_without_repeating_them(segs):
    rules = [Rule(**rule(segs, k, "Cho sửa đánh giá trong 3")) for k in ("r1", "r2")]
    user = Feature(**feature(segs, "f1", "Sửa", "chọn số sao", rules=["r1", "r2"]))
    left = apply_merge([*rules, user], Merge(giu="r1", bo=["r2"]))
    assert [i.key for i in left] == ["r1", "f1"] and user.rules == ["r1"]


def reasons(segs, items, giu, bo, ranks=RANKS):
    return merge_reasons(Merge(giu=giu, bo=bo), items, {s.id: s for s in segs}, ranks)


def test_merge_that_loses_a_number_is_refused(segs):
    vague = Rule(**rule(segs, "r1", "một số ngày"))
    exact = Rule(**rule(segs, "r2", "trong 3 ngày"))
    assert "3" in reasons(segs, [vague, exact], "r1", ["r2"])[0]
    assert reasons(segs, [vague, exact], "r2", ["r1"]) == []


def test_decided_or_firm_rule_is_not_replaced_by_a_weaker_one(segs):
    old = Rule(**rule(segs, "r1", "một số ngày"))
    new = Rule(**rule(segs, "r2", "trong 3 ngày"))
    assert "đã chốt" in reasons(segs, [old, new], "r2", ["r1"], {"cu.md": 0, "moi.md": 4})[0]
    maybe = Rule(**rule(segs, "r3", "trong 3 ngày", "Đề xuất: cho sửa trong 3 ngày"))
    assert "đề xuất" in reasons(segs, [new, maybe], "r3", ["r2"])[0]


def test_merge_needs_known_items_of_one_kind(segs):
    items = [
        Rule(**rule(segs, "r1", "một số ngày")),
        Feature(**feature(segs, "f1", "A", "chọn số sao")),
    ]
    assert "không có" in reasons(segs, items, "r1", ["r9"])[0]
    assert "khác loại" in reasons(segs, items, "r1", ["f1"])[0]
    assert reasons(segs, items, "r1", ["r1"]) and reasons(segs, items, "r1", [])


def test_question_is_closed_only_by_a_firm_statement_from_another_place(segs):
    asked = Question(**question(segs, "q1", "Hạn mở lại"))
    answer = Rule(**rule(segs, "r1", "trong 7 ngày"))
    same = Rule(**rule(segs, "r2", "Hạn mở lại"))
    maybe = Rule(**rule(segs, "r3", "trong 7 ngày", "Đề xuất: 7 ngày"))
    items = [asked, answer, same, maybe]
    assert closing_reasons(Closing(cau_hoi="q1", tra_loi_o="r1"), items) == []
    assert "cùng đoạn" in closing_reasons(Closing(cau_hoi="q1", tra_loi_o="r2"), items)[0]
    assert "đề xuất" in closing_reasons(Closing(cau_hoi="q1", tra_loi_o="r3"), items)[0]
    assert closing_reasons(Closing(cau_hoi="r1", tra_loi_o="q1"), items)


def test_every_pair_meets_in_some_list_when_the_lot_is_large(segs):
    items = [Rule(**rule(segs, f"r{n}", "một số ngày", "chữ " * 30 + str(n))) for n in range(40)]
    lists = catalogues(items, RANKS, {s.id: s for s in segs}, budget=2500)
    assert len(lists) > 1 and all(len(text) <= 2700 for text in lists)
    shown = [{k for k in (i.key for i in items) if f"\n{k} |" in text} for text in lists]
    assert all(any({a.key, b.key} <= s for s in shown) for a in items for b in items)


def test_home_is_the_section_a_feature_comes_from(segs):
    made = Feature(
        **feature(segs, "f1", "A", "chọn số sao", [criterion(segs, "Lỗi", "Thiếu nhận", True)])
    )
    text = " ".join(s.text for s in home(made, segs))
    assert "Hệ thống lưu đánh giá" in text and "7 ngày" not in text


def test_feature_without_main_flow_or_mostly_unread_needs_more(segs):
    only_error = feature(segs, "f1", "A", "Thiếu nhận", [criterion(segs, "L", "Thiếu nhận", True)])
    main = feature(segs, "f2", "B", "chọn số sao", [criterion(segs, "C", "chọn số sao")])
    everything = {s.id for s in segs}
    assert needs_more(Feature(**only_error), segs, everything)
    assert not needs_more(Feature(**main), segs, everything)
    assert needs_more(Feature(**main), segs, {where(segs, "chọn số sao").id})
    assert not needs_more(
        Feature(**feature(segs, "f3", "C", "chọn số sao", backlog=True)), segs, set()
    )


def lot(**more):
    segs = segments()
    return segs, WorkSession(segs, RANKS, load_guard_config(None), agent="thu", **more)


def play_until(session, answers, limit=40):
    reply = session.brief()
    steps = []
    for _ in range(limit):
        if reply["trang_thai"] != "dang_lam":
            break
        step = reply["phan_viec"]
        steps.append(step)
        reply = session.submit(step["buoc"], answers(step))
        assert reply["nhan"], reply
    return reply, steps


def extracted(segs, step):
    old = "gửi đánh giá cho" in step.get("tai_lieu", "")
    if step["loai"][0] == "TERM":
        extracted.old = old
        if old:
            return {
                "RULE": [rule(segs, "p1_r1", "một số ngày")],
                "Q": [question(segs, "p1_q1", "Hạn mở lại")],
            }
        return {"RULE": [rule(segs, "p2_r1", "trong 7"), rule(segs, "p2_r2", "trong 3 ngày")]}
    if extracted.old:
        return {"FEAT": [feature(segs, "p1_f1", "Gửi đánh giá", "gửi đánh giá cho", backlog=True)]}
    wrong = [criterion(segs, "Thiếu nhận xét", "Thiếu nhận", True)]
    made = feature(segs, "p2_f1", "Đánh giá", "chọn số sao", wrong, rules=["p2_r1", "p1_r1"])
    return {"FEAT": [made], "TC": [check("p2_t1", ["p2_f1#1"])]}


def addition(segs, **more):
    return {
        "ma": "bs1",
        "tinh_nang": "p2_f1",
        "tieu_chi": criterion(segs, "Gửi đánh giá", "chọn số sao"),
        "testcase": {
            "type": "TC",
            "title": "Gửi được",
            "preconditions": ["yêu cầu đã đóng"],
            "steps": ["gửi"],
            "expected": ["đã lưu"],
        },
        **more,
    }


def tidy(segs, step):
    if step["loai"] == ["GOP"]:
        return {"GOP": [{"giu": "p2_f1", "bo": ["p1_f1"]}]}
    if step["loai"] == ["GOP", "DONG_CAU_HOI"]:
        return {
            "GOP": [{"giu": "p2_r2", "bo": ["p1_r1"]}],
            "DONG_CAU_HOI": [{"cau_hoi": "p1_q1", "tra_loi_o": "p2_r1"}],
        }
    if step["loai"] == ["TIEU_CHI"]:
        return {"TIEU_CHI": [addition(segs)]}
    if step["sua"] or step["loai"] == ["GAN_QUY_TAC"]:
        return {}
    return extracted(segs, step)


def test_long_lot_ends_with_merge_closing_and_added_main_flow():
    segs, session = lot()
    done, steps = play_until(session, lambda step: tidy(segs, step))
    kinds = [s["loai"] for s in steps]
    assert kinds[4:7] == [["GOP"], ["GOP", "DONG_CAU_HOI"], ["TIEU_CHI"]]
    items = {i.type: [x for x in session.items if x.type == i.type] for i in session.items}
    assert len(items["FEAT"]) == 1 and len(items["RULE"]) == 2
    made = items["FEAT"][0]
    assert [a.title for a in made.acceptance] == ["Thiếu nhận xét", "Gửi đánh giá"]
    assert {c for t in items["TC"] for c in t.covers} == {a.id for a in made.acceptance}
    assert items["Q"][0].state == "answered" and items["Q"][0].blocking is False
    assert items["Q"][0].related == [r.id for r in items["RULE"] if "7" in r.statement.text]
    summary = done["tom_tat"]
    assert summary["cau_hoi_cho_ba"] == [] and summary["da_gop"] == 2
    assert summary["cau_hoi_da_dong"][0]["cau_hoi"] == "Hỏi p1_q1"
    assert "7 ngày" in summary["cau_hoi_da_dong"][0]["tra_loi"]


def test_added_criterion_is_checked_like_any_other():
    segs, session = lot()
    reply, _ = None, None
    step = session.brief()["phan_viec"]
    while step["loai"] != ["TIEU_CHI"]:
        step = session.submit(step["buoc"], tidy(segs, step))["phan_viec"]
    assert "p2_f1" in step["huong_dan"] and "Hệ thống lưu đánh giá" in step["tai_lieu"]
    bad = addition(segs)
    bad["tieu_chi"]["given"][0]["quote"] = "câu này không có trong tài liệu"
    reply = session.submit(step["buoc"], {"TIEU_CHI": [bad]})
    assert reply["nhan"] is False and reply["can_sua"] == ["bs1"]
    stranger = addition(segs, tinh_nang="p9_f9")
    reply = session.submit(step["buoc"], {"TIEU_CHI": [stranger]})
    assert "p9_f9" in reply["ly_do"][0]
    assert session.submit(step["buoc"], {"TIEU_CHI": [addition(segs)]})["nhan"] is True


def test_refused_merge_never_stops_the_lot():
    segs, session = lot()
    step = session.brief()["phan_viec"]
    while step["loai"] != ["GOP"]:
        step = session.submit(step["buoc"], tidy(segs, step))["phan_viec"]
    for _ in range(MAX_TRIES):
        reply = session.submit(step["buoc"], {"GOP": [{"giu": "p2_f1", "bo": ["la"]}]})
    assert reply["nhan"] is True and reply["trang_thai"] == "dang_lam"
    assert sum(i.type == "FEAT" for i in session.items) == 2


def test_one_item_cannot_be_merged_twice():
    segs, session = lot()
    step = session.brief()["phan_viec"]
    while step["loai"] != ["GOP"]:
        step = session.submit(step["buoc"], tidy(segs, step))["phan_viec"]
    twice = [{"giu": "p2_f1", "bo": ["p1_f1"]}, {"giu": "p1_f1", "bo": ["p2_f1"]}]
    reply = session.submit(step["buoc"], {"GOP": twice})
    assert reply["nhan"] is False and "đã nằm trong" in reply["ly_do"][0]


def test_large_catalogue_fits_in_one_reply():
    text = "# Dài\n" + "\n".join(f"- Quy tắc số {n} dài {'chữ ' * 25}" for n in range(400))
    segs = segments(old=text)
    session = WorkSession(segs, RANKS, load_guard_config(None), agent="thu")
    sizes = []

    def answers(step):
        sizes.append(len(json.dumps(session.brief(), ensure_ascii=False)))
        shown = [s for s in segs if f"[{s.id}]" in step.get("tai_lieu", "") and s.kind != "heading"]
        if step["loai"][0] != "TERM":
            return {}
        return {
            "RULE": [{**rule(segs, f"r{s.id}", s.text), "title": f"Quy tắc {s.id}"} for s in shown]
        }

    _, steps = play_until(session, answers, 80)
    assert sum(s["loai"] == ["GOP", "DONG_CAU_HOI"] for s in steps) > 1
    assert max(sizes) <= MAX_REPLY_CHARS


def test_merging_numbered_features_moves_tests_and_frees_old_criterion_ids(segs):
    kept = Feature(
        **feature(segs, "FEAT-0001", "A", "chọn số sao", [criterion(segs, "Gửi", "chọn số sao")])
    )
    lost = Feature(
        **feature(segs, "f9", "B", "chọn số sao", [criterion(segs, "Lưu", "lưu đánh giá")])
    )
    kept.id, kept.acceptance[0].id = "FEAT-0001", "AC-FEAT-0001-1"
    lost.id, lost.acceptance[0].id = "FEAT-0009", "AC-FEAT-0009-1"
    test = TestCase(**check("t1", ["AC-FEAT-0009-1"]))
    user = Question(**question(segs, "q1", "Hạn mở lại"), blocks=["FEAT-0009"])
    apply_merge([kept, lost, test, user], Merge(giu="FEAT-0001", bo=["f9"]))
    assert [a.id for a in kept.acceptance] == ["AC-FEAT-0001-1", None]
    assert test.covers == ["FEAT-0001#2"] and user.blocks == ["FEAT-0001"]


def test_feature_line_shows_the_section_it_comes_from(segs):
    items = [Feature(**feature(segs, k, k, "chọn số sao")) for k in ("f1", "f2")]
    text = catalogues(items, RANKS, {s.id: s for s in segs})[0]
    assert "mục: Đánh giá > Luồng chính" in text


def test_added_test_case_must_be_complete():
    segs, session = lot()
    step = session.brief()["phan_viec"]
    while step["loai"] != ["TIEU_CHI"]:
        step = session.submit(step["buoc"], tidy(segs, step))["phan_viec"]
    thin = addition(segs)
    del thin["testcase"]["preconditions"]
    reply = session.submit(step["buoc"], {"TIEU_CHI": [thin]})
    assert reply["nhan"] is False and "preconditions" in reply["ly_do"][0]


def test_features_born_in_repair_are_merged_before_the_next_check():
    segs, session = lot()
    state = {"born": False}

    def answers(step):
        if step["loai"] == ["GOP"] and state["born"]:
            assert "| Gửi nhận xét |" in step["tai_lieu"]
            return {"GOP": [{"giu": "FEAT-0001", "bo": ["moi"]}]}
        if step["sua"] and step["loai"] == ["FEAT"] and not state["born"]:
            state["born"] = True
            made = criterion(segs, "Gửi nhận xét", "lưu đánh giá")
            return {"FEAT": [feature(segs, "moi", "Gửi nhận xét", "chọn số sao", [made])]}
        if step["loai"][0] == "FEAT" and "tai_lieu" not in step:
            sent = extracted(segs, step)
            for made in sent["FEAT"]:
                made |= {"acceptance": [], "backlog": False}
            sent["TC"] = []
            return sent
        return {} if step["loai"] == ["TIEU_CHI"] else tidy(segs, step)

    play_until(session, answers)
    assert state["born"] and [i.type for i in session.items].count("FEAT") == 1
    made = next(i for i in session.items if i.type == "FEAT")
    assert "Gửi nhận xét" in [a.title for a in made.acceptance]
    assert len({a.id for a in made.acceptance}) == len(made.acceptance)


def test_refused_merge_can_be_withdrawn():
    segs, session = lot()
    step = session.brief()["phan_viec"]
    while step["loai"] != ["GOP"]:
        step = session.submit(step["buoc"], tidy(segs, step))["phan_viec"]
    refused = session.submit(step["buoc"], {"GOP": [{"giu": "p2_f1", "bo": ["la"]}]})
    assert refused["nhan"] is False and "không gửi lại" in refused["cach_sua"]
    assert session.submit(step["buoc"], {})["nhan"] is True


def test_test_case_of_a_removed_criterion_goes_with_it():
    segs, session = lot()
    step = session.brief()["phan_viec"]
    while step["loai"][0] != "FEAT":
        step = session.submit(step["buoc"], {})["phan_viec"]
    good = criterion(segs, "Gửi", "chọn số sao")
    broken = criterion(segs, "Lưu", "lưu đánh giá") | {"given": []}
    made = feature(segs, "p1_f1", "Đánh giá", "chọn số sao", [good, broken])
    tests = [check("t1", ["p1_f1#1"]), check("t2", ["p1_f1#2"]), check("t3", ["f1#1", "p1_f1#1"])]
    assert session.submit(step["buoc"], {"FEAT": [made], "TC": tests})["nhan"] is False
    session.submit(step["buoc"], {"FEAT": [made | {"acceptance": [good]}]})
    kept = {i.key: i.covers for i in session.items if i.type == "TC"}
    assert kept == {"t1": ["p1_f1#1"], "t3": ["f1#1", "p1_f1#1"]}
    assert "t2" in [r.item_key for r in session.rejections]


def test_decisions_can_be_reviewed_with_their_text():
    segs, session = lot()
    play_until(session, lambda step: tidy(segs, step))
    texts = [t for m in session.merged for t in m["bo"]]
    assert any("một số ngày" in t for t in texts)


def loose(segs, step):
    """Như lô thường, nhưng tính năng không nhắc tới quy tắc nào."""
    sent = tidy(segs, step)
    for made in sent.get("FEAT", []):
        made["rules"] = []
    return sent


def link_step(segs, session):
    step = session.brief()["phan_viec"]
    while step["loai"] != ["GAN_QUY_TAC"]:
        step = session.submit(step["buoc"], loose(segs, step))["phan_viec"]
    return step


def test_rules_left_alone_are_linked_by_the_agent_and_the_rest_stay_as_warnings():
    segs, session = lot()
    step = link_step(segs, session)
    assert "p2_r1" in step["tai_lieu"] and "p2_r2" in step["tai_lieu"]
    assert "p2_f1 |" in step["tai_lieu"] and "không gán" in step["huong_dan"]
    sent = {"GAN_QUY_TAC": [{"tinh_nang": "p2_f1", "quy_tac": ["p2_r2"]}]}
    done = session.submit(step["buoc"], sent)
    assert done["trang_thai"] == "xong"
    made = next(i for i in session.items if i.type == "FEAT")
    rules = {i.id: i for i in session.items if i.type == "RULE"}
    assert [rules[r].statement.text[:12] for r in made.rules] == ["Cho sửa đánh"]
    left = [f for f in session.result.findings if f.criterion == "A06"]
    assert len(left) == 1 and left[0].severity == "warning"
    assert session.result.verdict == "PASS_WITH_WARNINGS"
    summary = done["tom_tat"]
    assert (summary["da_gan"], summary["quy_tac_chua_gan"]) == (1, 1)
    assert session.linked[0]["tinh_nang"].startswith("Đánh giá")


def test_link_must_name_a_known_feature_and_listed_rules():
    segs, session = lot()
    step = link_step(segs, session)
    wrong = {"tinh_nang": "p9_f9", "quy_tac": ["p2_r1"]}
    reply = session.submit(step["buoc"], {"GAN_QUY_TAC": [wrong]})
    assert reply["nhan"] is False and "p9_f9" in reply["ly_do"][0]
    wrong = {"tinh_nang": "p2_f1", "quy_tac": ["p2_r1", "la"]}
    reply = session.submit(step["buoc"], {"GAN_QUY_TAC": [wrong]})
    assert reply["nhan"] is False and "la" in reply["ly_do"][0]
    empty = {"GAN_QUY_TAC": [{"tinh_nang": "p2_f1", "quy_tac": []}]}
    assert session.submit(step["buoc"], empty)["trang_thai"] == "xong" and session.linked == []


def test_technical_rules_and_linked_rules_are_not_listed(segs):
    made = [Rule(**rule(segs, f"r{n}", "trong 3 ngày")) for n in range(3)]
    made[1].kind = "technical"
    user = Feature(**feature(segs, "f1", "A", "chọn số sao", rules=["r0"]))
    assert [r.key for r in loose_rules([*made, user])] == ["r2"]


def test_link_lists_show_every_rule_with_every_feature(segs):
    by_id = {s.id: s for s in segs}
    rules = [Rule(**rule(segs, f"r{n}", "trong 3", "chữ " * 30 + str(n))) for n in range(20)]
    features = [Feature(**feature(segs, f"f{n}", "tên " * 20, "chọn số sao")) for n in range(20)]
    lists = link_lists(rules, features, RANKS, by_id, budget=3000)
    assert len(lists) > 1 and max(map(len, lists)) <= 3300
    pairs = {
        (r.key, f.key)
        for text in lists
        for r in rules
        for f in features
        if f"\n{r.key} |" in text and f"\n{f.key} |" in text
    }
    assert len(pairs) == 400
