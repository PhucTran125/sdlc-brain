"""Xử lý bài nộp: chạy các vòng trích xuất/guard/sửa và ghi kết quả vào DB."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import models as db
from ..evalset.qualify import current_state
from ..extract import Extractor
from ..extract.repair import Answer
from ..githost import GitHostError, ids_from_paths
from ..guard import GuardConfig
from ..guard.llm_layer import GUARD_PROMPT_VERSION
from ..llm import BudgetExceeded, LLMError, LLMProvider, Meter
from ..pipeline import Inputs, Previous, RunResult, run_rounds
from ..settings import Settings
from .accounts import active_account
from .git_access import HostFactory
from .git_errors import explain
from .ingest import load_segments
from .persist import load_findings, load_items, persist_round
from .providers import ProviderFactory, versions

STATUS_BY_VERDICT = {
    "PASS": "passed",
    "PASS_WITH_WARNINGS": "warned",
    "FAIL": "needs_ba",
    "ESCALATED": "escalated",
}
UNFINISHED = {"received", "queued", "processing"}


def _raw_ids(session: Session, sub_id: int) -> list[int]:
    return list(
        session.execute(
            select(db.SubmissionRaw.raw_id).where(db.SubmissionRaw.submission_id == sub_id)
        ).scalars()
    )


def _pending_answers(session: Session, sub: db.Submission, previous: Previous) -> list[Answer]:
    open_in_kb = {
        i.id for i in previous.items if getattr(i, "state", None) == "open" and i.type == "Q"
    }
    rows = session.execute(
        select(db.Question).where(
            db.Question.submission_id == sub.id, db.Question.state == "answered"
        )
    ).scalars()
    answers: list[Answer] = []
    for q in rows:
        if q.kb_id not in open_in_kb or q.answer_raw_id is None:
            continue
        segs = session.execute(
            select(db.RawSegment)
            .where(db.RawSegment.raw_id == q.answer_raw_id)
            .order_by(db.RawSegment.ordinal)
        ).scalars()
        seg = next((s for s in segs if f"{q.kb_id}:" in s.text), None)
        if seg is not None:
            answers.append(Answer(q.kb_id, q.answer_text or "", seg.id))
    return answers


def _fail(session: Session, sub_id: int, message: str) -> None:
    session.rollback()
    sub = session.get(db.Submission, sub_id)
    if sub is not None:
        sub.status = "error"
        sub.error = message[:500]


def _kb_ids(
    session: Session, sub: db.Submission, hosts: HostFactory | None, account_id: int | None
) -> set[str]:
    project = session.get_one(db.Project, sub.project_id)
    account = active_account(session, account_id)
    if hosts is None or (project.git_server_id is None and account is None):
        return set()
    if account is None:
        raise GitHostError(
            "không rõ ai bấm chạy hoặc tài khoản đã khóa, hãy bấm chạy lại", plain=True
        )
    host = hosts(session, project, account)
    return ids_from_paths(host.list_files("kb")) if host else set()


def _shadow(session: Session, guard: LLMProvider | None, settings: Settings) -> bool:
    if guard is None or not settings.guard_needs_qualification:
        return False
    state = current_state(session, guard.profile.name, "guard_llm", GUARD_PROMPT_VERSION)
    return state != "enabled"


def _run(
    session: Session,
    sub: db.Submission,
    settings: Settings,
    factory: ProviderFactory,
    cfg: GuardConfig,
    previous: Previous | None,
    hosts: HostFactory | None,
    account_id: int | None,
) -> None:
    raw_ids = _raw_ids(session, sub.id)
    segments, ranks = load_segments(session, raw_ids)
    meter = Meter(budget_usd=settings.budget_usd_per_submission)
    try:
        providers = factory(meter)
    except LLMError as exc:
        _fail(session, sub.id, f"cấu hình AI chưa dùng được: {exc}")
        return
    try:
        existing = _kb_ids(session, sub, hosts, account_id)
    except GitHostError as exc:
        _fail(session, sub.id, f"Không đọc được kho tri thức. {explain(exc, 'đọc kho')}")
        return
    inputs = Inputs(
        segments,
        ranks,
        Extractor(providers.extractor),
        cfg,
        providers.guard,
        existing,
        run_id=f"sub-{sub.id}",
        raws=sorted(ranks),
        shadow_llm=_shadow(session, providers.guard, settings),
    )
    answers = _pending_answers(session, sub, previous) if previous else []
    guard_profile = providers.guard.profile if providers.guard else None

    def save(result: RunResult) -> None:
        persist_round(
            session, sub, result, segments, providers.extractor.profile, guard_profile, versions()
        )
        session.flush()

    sub.status = "processing"
    session.commit()
    try:
        final = run_rounds(inputs, previous, answers, on_round=save)
    except BudgetExceeded as exc:
        _fail(session, sub.id, f"vượt ngân sách: {exc}")
        return
    except LLMError as exc:
        _fail(session, sub.id, f"lỗi LLM: {exc}")
        return
    sub.status = STATUS_BY_VERDICT[final.verdict]
    sub.error = None


def abandon_submission(session: Session, sub_id: int, message: str) -> None:
    sub = session.get(db.Submission, sub_id)
    if sub is not None and sub.status in UNFINISHED:
        sub.status = "error"
        sub.error = message[:500]


def process_submission(
    session: Session,
    sub_id: int,
    settings: Settings,
    factory: ProviderFactory,
    cfg: GuardConfig,
    hosts: HostFactory | None = None,
    account_id: int | None = None,
) -> None:
    sub = session.get(db.Submission, sub_id)
    if sub is None or sub.status not in UNFINISHED:
        return
    _run(session, sub, settings, factory, cfg, None, hosts, account_id)


def repair_submission(
    session: Session,
    sub_id: int,
    settings: Settings,
    factory: ProviderFactory,
    cfg: GuardConfig,
    hosts: HostFactory | None = None,
    account_id: int | None = None,
) -> None:
    sub = session.get(db.Submission, sub_id)
    if sub is None or sub.status not in {"queued", "processing"} or sub.round == 0:
        return
    previous = Previous(
        items=load_items(session, sub.id, sub.round),
        findings=load_findings(session, sub.id, sub.round),
        round_no=sub.round,
    )
    _run(session, sub, settings, factory, cfg, previous, hosts, account_id)
