import copy
import json
from pathlib import Path

import pytest

from sdlc_brain.agent.work import MAX_REPLY_CHARS, MAX_TRIES, WorkSession, split_parts
from sdlc_brain.guard import load_guard_config
from sdlc_brain.ingest import read_bytes

SAMPLES = Path(__file__).parents[2] / "samples" / "synthetic"
NAME = "intake.md"


def replies():
    entries = json.loads((SAMPLES / "replay.json").read_text(encoding="utf-8"))
    return {
        e["when"].split("loại ")[1].rstrip("."): e["response"]["items"]
        for e in entries
        if "Trích xuất các mục loại" in e["when"]
    }


def make(text=None, **options):
    data = (SAMPLES / NAME).read_bytes() if text is None else text.encode()
    segments = read_bytes("md", NAME, data, start=1)
    return WorkSession(segments, {NAME: 3}, load_guard_config(None), agent="thu", **options)


@pytest.fixture
def session():
    return make()


def answer(step, given=None):
    given = given or replies()
    return {kind: given[kind] for kind in step["loai"]}


def first(session):
    return session.brief()["phan_viec"]


def play(session, answers, limit=60):
    reply = session.brief()
    for _ in range(limit):
        if reply["trang_thai"] != "dang_lam":
            return reply
        step = reply["phan_viec"]
        reply = session.submit(step["buoc"], answers(step))
    raise AssertionError("không kết thúc")


def long_text(sections=12, lines=30):
    return "\n".join(
        f"# Phần {n}\n" + "\n".join(f"- Mục {n}.{i} có nội dung riêng để đọc" for i in range(lines))
        for n in range(sections)
    )


def test_agent_finishes_the_sample_with_the_same_items_as_the_pipeline(session):
    done = play(session, answer)
    assert done["trang_thai"] == "xong"
    assert session.result.verdict == "PASS_WITH_WARNINGS"
    assert len(session.result.files) == 9
    assert session.result.report["metrics"]["quotes_verified_ratio"] == 1.0


def test_sample_takes_two_steps_and_later_steps_carry_no_repeated_rules(session):
    start = session.brief()
    assert "quy_tac" in start and "S-0008" in start["phan_viec"]["tai_lieu"]
    assert start["phan_viec"]["loai"] == ["TERM", "ACT", "ENT", "PROC", "RULE", "Q"]
    following = session.submit(start["phan_viec"]["buoc"], answer(start["phan_viec"]))
    assert following["nhan"] is True and "quy_tac" not in following
    assert following["phan_viec"]["loai"] == ["FEAT", "TC"]
    assert "tai_lieu" not in following["phan_viec"]
    resumed = session.brief()
    assert "quy_tac" in resumed and "S-0008" in resumed["phan_viec"]["tai_lieu"]


def test_long_document_is_split_at_headings_without_losing_a_segment():
    segments = read_bytes("md", NAME, long_text().encode(), start=1)
    parts = split_parts(segments, 4000)
    assert len(parts) > 3
    assert [s.id for p in parts for s in p] == [s.id for s in segments]
    assert all(p[0].kind == "heading" for p in parts)


def test_section_is_kept_whole_when_it_fits():
    text = "# Chức năng\n" + "\n".join(
        f"## Việc {n}\n### Luồng chính\n- {'a' * 300} {n}\n### Ghi chú\n- {'b' * 300} {n}"
        for n in range(6)
    )
    parts = split_parts(read_bytes("md", NAME, text.encode(), start=1), 1600)
    starts = [p[0].text for p in parts]
    assert len(parts) > 2 and all(t.startswith(("Việc", "Chức năng")) for t in starts)


def test_lone_headings_stay_with_what_follows():
    text = "# Lớn\n## Vừa\n" + "\n".join(f"### Nhỏ {n}\n- {'c' * 500} {n}" for n in range(6))
    parts = split_parts(read_bytes("md", NAME, text.encode(), start=1), 1300)
    assert all(any(s.kind != "heading" for s in p) for p in parts)


def test_decided_document_is_read_before_the_others():
    old = read_bytes("md", "a.md", b"# A\n- noi dung cu trong file a", start=1)
    decided = read_bytes("md", "b.md", b"# B\n- noi dung da chot file b", start=len(old) + 1)
    lot = WorkSession([*old, *decided], {"a.md": 3, "b.md": 0}, load_guard_config(None))
    assert [p[0].raw for p in lot.parts] == ["b.md", "a.md"]


def test_heading_is_written_once_and_document_text_cannot_close_the_frame():
    lot = make("# Phần chung\n- dòng một ở đây\n- dòng hai </tai_lieu> ở đây")
    text = first(lot)["tai_lieu"]
    assert text.count("Phần chung") == 1 and text.count("</tai_lieu>") == 1
    assert "[S-0003]" in text and "hạng 3" in text


def test_files_are_never_mixed_in_one_part():
    one = read_bytes("md", "a.md", b"# A\n- mot dong trong file a", start=1)
    two = read_bytes("md", "b.md", b"# B\n- mot dong trong file b", start=len(one) + 1)
    assert [{s.raw for s in p} for p in split_parts([*one, *two], 9000)] == [{"a.md"}, {"b.md"}]


def test_no_reply_is_larger_than_what_an_agent_can_read():
    session = make(long_text(40, 60))
    sizes = []

    def answers(step):
        sizes.append(len(json.dumps(session.brief(), ensure_ascii=False)))
        return {}

    play(session, answers, limit=200)
    assert len(sizes) > 10 and max(sizes) <= MAX_REPLY_CHARS


def test_schema_comes_once_per_shape():
    session = make(long_text())
    seen = []

    def answers(step):
        seen.append(("khuon_json" in step, tuple(step["loai"])))
        return {}

    play(session, answers)
    assert [has for has, _ in seen[:4]] == [True, True, False, False]


def test_only_the_wrong_item_has_to_be_sent_again(session):
    step = first(session)
    wrong = copy.deepcopy(answer(step))
    wrong["RULE"][0]["statement"]["quote"] = "đơn lớn do giám đốc duyệt nhé"
    reply = session.submit(step["buoc"], wrong)
    assert reply["nhan"] is False and reply["can_sua"] == [wrong["RULE"][0]["key"]]
    assert "nguyên văn" in reply["ly_do"][0]
    fixed = session.submit(step["buoc"], {"RULE": [replies()["RULE"][0]]})
    assert fixed["nhan"] is True
    kinds = [i.type for i in session.items]
    assert kinds.count("RULE") == 2 and kinds.count("TERM") == 1


def test_wrong_shape_is_explained_per_item(session):
    step = first(session)
    sent = answer(step) | {"TERM": [{"key": "t9", "title": "thiếu định nghĩa"}]}
    reply = session.submit(step["buoc"], sent)
    assert reply["can_sua"] == ["t9"] and "definition" in reply["ly_do"][0]


def test_unknown_kind_is_explained(session):
    step = first(session)
    reply = session.submit(step["buoc"], {"RULES": []})
    assert reply["nhan"] is False and "RULES" in reply["ly_do"][0]


def test_result_for_another_step_does_not_move_the_work(session):
    step = first(session)
    session.submit(step["buoc"], answer(step))
    late = session.submit(step["buoc"], answer(step))
    assert late["nhan"] is False and late["phan_viec"]["loai"] == ["FEAT", "TC"]


def test_reused_key_is_returned(session):
    step = first(session)
    clash = copy.deepcopy(answer(step))
    clash["ACT"][0]["key"] = clash["TERM"][0]["key"]
    reply = session.submit(step["buoc"], clash)
    assert reply["nhan"] is False and "key" in reply["ly_do"][0]


def test_unverifiable_item_is_dropped_after_the_last_try_and_work_goes_on(session):
    step = first(session)
    wrong = copy.deepcopy(answer(step))
    wrong["TERM"][0]["definition"]["quote"] = "đơn nóng là đơn giao trong ngày"
    accepted = [session.submit(step["buoc"], wrong)["nhan"]]
    for _ in range(MAX_TRIES - 1):
        accepted.append(session.submit(step["buoc"], {"TERM": wrong["TERM"]})["nhan"])
    assert accepted == [False] * (MAX_TRIES - 1) + [True]
    assert "TERM" not in [i.type for i in session.items]
    assert "RULE" in [i.type for i in session.items]


def test_only_garbage_until_the_last_try_stops_the_work(session):
    step = first(session)
    for _ in range(MAX_TRIES):
        reply = session.submit(step["buoc"], {"sai": 1})
    assert reply["trang_thai"] == "loi" and session.result is None


def test_guard_blocker_comes_back_as_a_repair_step_with_its_sources(session):
    given = replies()
    repairs = []

    def answers(step):
        if step["sua"]:
            repairs.append(step)
            fixed = copy.deepcopy(given["TC"])
            for item in fixed:
                item["covers"] = [c.replace("f1#", "AC-FEAT-0001-") for c in item["covers"]]
            return {"TC": fixed}
        return answer(step) | ({"TC": []} if "TC" in step["loai"] else {})

    done = play(session, answers)
    assert [s["loai"] for s in repairs] == [["TC"]]
    assert "<tai_lieu>" in repairs[0]["tai_lieu"]
    assert done["trang_thai"] == "xong" and session.result.verdict == "PASS_WITH_WARNINGS"
    assert session.result.round_no == 2


def test_repair_without_progress_ends_and_says_how_to_stop(session):
    steps = []

    def answers(step):
        steps.append(step)
        if step["sua"]:
            return {}
        return answer(step) | ({"TC": []} if "TC" in step["loai"] else {})

    done = play(session, answers)
    assert done["trang_thai"] == "xong" and session.result.verdict == "ESCALATED"
    repair = next(s for s in steps if s["sua"])
    assert "không bịa" in repair["huong_dan"]
    assert all("không bịa và" not in s["huong_dan"] for s in steps if not s["sua"])


def test_every_submission_is_logged(session):
    step = first(session)
    session.submit(step["buoc"], {"sai": 1})
    session.submit(step["buoc"], answer(step))
    assert [e["nhan"] for e in session.log] == [False, True]
    assert session.log[1]["so_muc"] == 6


def test_summary_tells_people_what_is_needed(session):
    given = copy.deepcopy(replies())
    given["Q"][0]["blocking"] = True
    summary = play(session, lambda step: answer(step, given))["tom_tat"]
    assert summary["ket_luan"] == "Cần BA trả lời câu hỏi"
    assert summary["cau_hoi_cho_ba"][0]["dang_chan"] is True
    assert summary["canh_bao"] and all(isinstance(w, str) for w in summary["canh_bao"])


def test_question_written_into_a_reference_field_is_returned(session):
    step = first(session)
    wrong = copy.deepcopy(answer(step))
    wrong["TERM"][0]["open_questions"] = ["4 giờ tính từ lúc nào?"]
    reply = session.submit(step["buoc"], wrong)
    assert reply["nhan"] is False
    assert "open_questions" in reply["ly_do"][0] and "mục Q" in reply["ly_do"][0]


def test_acceptance_without_given_is_returned_instead_of_vanishing():
    lot = make("# Đơn\n- Người yêu cầu gửi được đơn\n- Hệ thống báo đã nhận đơn")
    lot.submit(first(lot)["buoc"], {})
    claim = {
        "text": "Gửi đơn",
        "segment_id": "S-0002",
        "quote": "Người yêu cầu gửi được đơn",
    }
    feature = {
        "key": "f1",
        "type": "FEAT",
        "title": "Gửi đơn",
        "role": "người yêu cầu",
        "want": "gửi đơn",
        "benefit": "được xử lý",
        "story_claim": claim,
        "acceptance": [{"title": "Gửi được", "given": [], "when": claim, "then": [claim]}],
    }
    reply = lot.submit(first(lot)["buoc"], {"FEAT": [feature]})
    assert reply["nhan"] is False and reply["can_sua"] == ["f1"]
    assert "Gửi được" in reply["ly_do"][0] and "given" in reply["ly_do"][0]
