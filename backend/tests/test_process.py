import pytest
from sqlalchemy import select

from sdlc_brain.db import models as tables
from sdlc_brain.db import queue
from sdlc_brain.guard import GuardConfig
from sdlc_brain.llm import BudgetExceeded
from sdlc_brain.llm.fake import FakeProvider
from sdlc_brain.services.accounts import dev_account
from sdlc_brain.services.ingest import ingest_raw
from sdlc_brain.services.process import process_submission, repair_submission
from sdlc_brain.services.providers import Providers
from sdlc_brain.services.submissions import (
    SubmissionError,
    create_submission,
    retry_submission,
    submit_answers,
)
from sdlc_brain.settings import Settings
from sdlc_brain.store import LocalRawStore

from .scripts import SAMPLES, scripted

LIMIT = 1024 * 1024


@pytest.fixture
def setup(db, tmp_path):
    project = db_project(db)
    store = LocalRawStore(tmp_path)
    text = (SAMPLES / "intake.md").read_bytes()
    raw = ingest_raw(
        db,
        store,
        project_id=project.id,
        name="intake.md",
        data=text,
        user=dev_account(db, "ba1"),
        max_bytes=LIMIT,
    )
    sub = create_submission(
        db, project_id=project.id, raw_ids=[raw.id], title="Duyệt đơn", user=dev_account(db, "ba1")
    )
    db.commit()
    return project, store, sub


def db_project(session):
    project = tables.Project(name="demo")
    session.add(project)
    session.commit()
    return project


def settings():
    return Settings(budget_usd_per_submission=5.0)


def test_process_passes_and_persists(db, setup):
    _, _, sub = setup
    process_submission(db, sub.id, settings(), scripted(), GuardConfig())
    db.commit()
    row = db.get(tables.Submission, sub.id)
    assert row.status == "warned" and row.verdict == "PASS_WITH_WARNINGS" and row.round == 1
    items = db.execute(select(tables.DraftItem)).scalars().all()
    assert len(items) == 9 and all(i.body_md and i.frontmatter["id"] == i.kb_id for i in items)
    refs = db.execute(select(tables.SourceRef)).scalars().all()
    assert refs and all(r.match == "exact" for r in refs)
    runs = {r.role for r in db.execute(select(tables.Run)).scalars()}
    assert runs == {"extractor", "guard_llm"}
    assert db.execute(select(tables.Question)).scalars().one().state == "open"


def test_bad_quote_self_repairs_then_escalates(db, setup):
    _, _, sub = setup
    process_submission(db, sub.id, settings(), scripted(bad_quote=True), GuardConfig())
    db.commit()
    row = db.get(tables.Submission, sub.id)
    assert row.status == "escalated" and row.round == 2
    rounds = {f.round for f in db.execute(select(tables.Finding)).scalars()}
    assert rounds == {1, 2}


def test_blocking_question_then_answer_flow(db, setup):
    _, store, sub = setup
    factory = scripted(blocking=True)
    process_submission(db, sub.id, settings(), factory, GuardConfig())
    db.commit()
    assert db.get(tables.Submission, sub.id).status == "needs_ba"
    question = db.execute(select(tables.Question)).scalars().one()
    with pytest.raises(SubmissionError):
        submit_answers(
            db,
            store,
            submission_id=sub.id,
            answers={"Q-9999": "x"},
            user=dev_account(db, "ba1"),
            max_bytes=LIMIT,
        )
    submit_answers(
        db,
        store,
        submission_id=sub.id,
        answers={question.kb_id: "Tính trước thuế"},
        user=dev_account(db, "ba1"),
        max_bytes=LIMIT,
    )
    db.commit()
    job = queue.claim(db, "w")
    assert job is not None and job.kind in {"process", "repair"}
    while job is not None and job.kind != "repair":
        queue.complete(db, job.id)
        job = queue.claim(db, "w")
    assert job is not None
    repair_submission(db, sub.id, settings(), factory, GuardConfig())
    db.commit()
    row = db.get(tables.Submission, sub.id)
    assert row.status in {"passed", "warned"} and row.round == 2
    assert db.get(tables.Question, question.id).state == "answered"
    answer_raw = db.get(tables.RawItem, db.get(tables.Question, question.id).answer_raw_id)
    assert answer_raw.kind == "ba-answer" and answer_raw.source_rank == 1


def test_budget_exceeded_marks_error_and_retry_requeues(db, setup):
    _, _, sub = setup

    def exploding(request):
        raise BudgetExceeded("giả lập")

    def factory(meter):
        return Providers(FakeProvider(exploding), None)

    process_submission(db, sub.id, settings(), factory, GuardConfig())
    db.commit()
    row = db.get(tables.Submission, sub.id)
    assert row.status == "error" and "ngân sách" in row.error
    retry_submission(db, sub.id, dev_account(db, "ba1"))
    assert row.status == "queued" and row.error is None


def test_create_submission_rejects_foreign_raw(db, setup):
    project, _, _ = setup
    with pytest.raises(SubmissionError):
        create_submission(
            db, project_id=project.id, raw_ids=[999], title="x", user=dev_account(db, "ba1")
        )
    with pytest.raises(SubmissionError):
        create_submission(
            db, project_id=project.id, raw_ids=[], title="x", user=dev_account(db, "ba1")
        )


def test_retry_only_for_error_status(db, setup):
    _, _, sub = setup
    with pytest.raises(SubmissionError):
        retry_submission(db, sub.id, dev_account(db, "ba1"))
    row = db.get(tables.Submission, sub.id)
    row.status = "error"
    retry_submission(db, sub.id, dev_account(db, "ba1"))
    assert row.status == "queued"


def test_guard_runs_in_shadow_until_qualified(db, setup):
    _, _, sub = setup
    finding = {
        "criterion": "T03",
        "item": "",
        "message": "thêm điều kiện",
        "quote": "Đơn trên 5 triệu thì phải trưởng phòng duyệt",
        "segment_id": "S-0008",
        "quote_b": "",
        "segment_b": "",
        "confidence": "high",
        "suggested_fix": "",
    }
    process_submission(db, sub.id, settings(), scripted(guard_findings=[finding]), GuardConfig())
    db.commit()
    row = db.get(tables.Submission, sub.id)
    saved = db.execute(select(tables.Finding).where(tables.Finding.method == "llm")).scalars().all()
    assert saved and all(f.demoted and f.severity == "warning" for f in saved)
    assert row.status in {"passed", "warned"}


def test_qualified_guard_can_block(db, setup):
    _, _, sub = setup
    finding = {
        "criterion": "T03",
        "item": "",
        "message": "thêm điều kiện",
        "quote": "Đơn trên 5 triệu thì phải trưởng phòng duyệt",
        "segment_id": "S-0008",
        "quote_b": "",
        "segment_b": "",
        "confidence": "high",
        "suggested_fix": "",
    }
    db.add(
        tables.LlmQualification(
            profile="fake",
            role="guard_llm",
            prompt_version="guard-v1",
            checklist_version="gate0-v1",
            results={},
            state="enabled",
        )
    )
    db.commit()
    process_submission(db, sub.id, settings(), scripted(guard_findings=[finding]), GuardConfig())
    db.commit()
    saved = db.execute(select(tables.Finding).where(tables.Finding.method == "llm")).scalars().all()
    assert any(f.severity == "blocker" and not f.demoted for f in saved)
    assert db.get(tables.Submission, sub.id).status in {"needs_ba", "escalated"}
