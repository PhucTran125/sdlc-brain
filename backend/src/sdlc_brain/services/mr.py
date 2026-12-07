"""Mở MR/PR cho bài nộp đã qua guard: kiểm lại toàn vẹn rồi ghi nhánh kb-draft và mở review."""

from __future__ import annotations

import hashlib
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.render import item_path, render_item
from ..db import models as tables
from ..githost import GitHost, GitHostError, host_for
from ..guard.findings import Finding
from ..settings import Settings
from .ingest import load_segments
from .persist import load_findings, load_items

HostFactory = Callable[[tables.Project], GitHost | None]
OPENABLE = {"PASS", "PASS_WITH_WARNINGS"}
LABELS = ["gate-0", "kb-draft"]


class MergeRequestError(Exception):
    pass


def default_hosts(settings: Settings) -> HostFactory:
    def make(project: tables.Project) -> GitHost | None:
        return host_for(project.git_host, project.git_project, settings)

    return make


def _raw_ids(session: Session, sub_id: int) -> list[int]:
    return list(
        session.execute(
            select(tables.SubmissionRaw.raw_id).where(tables.SubmissionRaw.submission_id == sub_id)
        ).scalars()
    )


def _files(session: Session, sub: tables.Submission) -> dict[str, str]:
    segments, _ = load_segments(session, _raw_ids(session, sub.id))
    by_id = {s.id: s for s in segments}
    stored = {
        d.kb_id: d.content_sha
        for d in session.execute(
            select(tables.DraftItem).where(
                tables.DraftItem.submission_id == sub.id, tables.DraftItem.round == sub.round
            )
        ).scalars()
    }
    files: dict[str, str] = {}
    for item in load_items(session, sub.id, sub.round):
        text = render_item(item, by_id)
        if hashlib.sha256(text.encode()).hexdigest() != stored.get(item.id or ""):
            raise MergeRequestError(f"nội dung {item.id} đã đổi so với bản guard đã kiểm")
        files[item_path(item)] = text
    return files


def description(sub: tables.Submission, findings: list[Finding], sha: str) -> str:
    warnings = [f for f in findings if f.severity == "warning" or f.demoted]
    lines = [
        f"## Báo cáo Cổng 0: {sub.verdict}",
        "",
        f"- Bài nộp: #{sub.id} ({sub.title})",
        f"- Số vòng: {sub.round}",
        f"- Commit được kiểm: `{sha}`",
        f"- Cảnh báo: {len(warnings)}",
        "",
    ]
    for f in warnings[:50]:
        mark = " (hạ cấp: không xác minh được trích dẫn)" if f.demoted else ""
        lines.append(f"- {f.criterion}{mark}: {f.message}")
    return "\n".join(lines)


def open_merge_request(session: Session, sub_id: int, host: GitHost | None) -> None:
    sub = session.get(tables.Submission, sub_id, with_for_update=True)
    if sub is None or sub.status not in {"passed", "warned"}:
        raise MergeRequestError("bài nộp chưa ở trạng thái được mở MR")
    if sub.verdict not in OPENABLE:
        raise MergeRequestError("chỉ mở MR khi verdict là PASS hoặc PASS_WITH_WARNINGS")
    if host is None:
        raise MergeRequestError("dự án chưa cấu hình Git host")
    findings = load_findings(session, sub.id, sub.round)
    if any(f.severity == "blocker" and not f.demoted for f in findings):
        raise MergeRequestError("còn phát hiện chặn")
    files = _files(session, sub)
    branch = f"kb-draft/s{sub.id}"
    try:
        host.create_branch(branch)
        commit = host.commit_files(branch, files, f"kb: chuẩn hóa bài nộp #{sub.id} ({sub.title})")
        review = host.open_review(
            branch,
            f"[kb-draft] {sub.title}",
            description(sub, findings, commit.sha),
            LABELS,
        )
    except GitHostError as exc:
        raise MergeRequestError(str(exc)) from exc
    sub.branch, sub.mr_iid, sub.mr_url, sub.status = branch, review.number, review.url, "mr_opened"
    session.add(
        tables.AuditEvent(
            actor="system",
            action="mr.open",
            subject_type="submission",
            subject_id=str(sub.id),
            detail={"branch": branch, "commit": commit.sha, "base": commit.base_sha},
        )
    )


def sync_review(session: Session, sub_id: int, host: GitHost | None) -> str:
    sub = session.get(tables.Submission, sub_id, with_for_update=True)
    if sub is None or sub.mr_iid is None or host is None:
        raise MergeRequestError("bài nộp chưa có MR")
    state = host.review_state(sub.mr_iid).state
    if state == "merged":
        sub.status = "merged"
    return state
