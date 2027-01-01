"""Đưa bài nộp vào kho: mở MR từ bản guard đã kiểm, rồi merge đúng bản đó khi có người duyệt.

Mọi lời gọi Git dùng token của người bấm, nên Git ghi đúng tên và tự kiểm quyền của họ.
"""

from __future__ import annotations

import contextlib
import hashlib
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.render import item_path, render_item
from ..db import models as tables
from ..db import queue
from ..githost import GitHost, GitHostError, ids_from_paths
from ..githost.base import CONFLICT
from ..guard.findings import Finding
from . import audit
from .accounts import now
from .git_errors import SIGN_IN_AGAIN, UNSTABLE, explain
from .ingest import load_segments
from .persist import load_findings, load_items
from .renumber import renumber

OPENABLE = {"PASS", "PASS_WITH_WARNINGS"}
LABELS = ["gate-0", "kb-draft"]
READY = {"passed", "warned"}
REOPEN = (
    "MR xung đột với nhánh gốc, thường do lô khác vừa vào kho trước. Bấm Rút đề xuất rồi mở lại,"
    " ứng dụng sẽ cấp mã mới cho mục bị trùng"
)


class MergeRequestError(Exception):
    pass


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


def description(
    sub: tables.Submission,
    findings: list[Finding],
    sha: str,
    proposer: tables.Account | None = None,
    renamed: dict[str, str] | None = None,
) -> str:
    warnings = [f for f in findings if f.severity == "warning" or f.demoted]
    lines = [
        f"## Báo cáo Cổng 0: {sub.verdict}",
        "",
        f"- Bài nộp: #{sub.id} ({sub.title})",
        *([f"- Người đề xuất: {proposer.name} ({proposer.code})"] if proposer else []),
        f"- Số vòng: {sub.round}",
        f"- Commit được kiểm: `{sha}`",
        f"- Cảnh báo: {len(warnings)}",
        "",
    ]
    if renamed:
        lines.append("Đã cấp mã mới vì kho đã có mục khác dùng mã cũ:")
        lines += [f"- {old} → {new}" for old, new in renamed.items()]
        lines.append("")
    for f in warnings[:50]:
        mark = " (hạ cấp: không xác minh được trích dẫn)" if f.demoted else ""
        lines.append(f"- {f.criterion}{mark}: {f.message}")
    return "\n".join(lines)


def ready_status(sub: tables.Submission) -> str:
    return "passed" if sub.verdict == "PASS" else "warned"


def request_opening(session: Session, sub: tables.Submission, account: tables.Account) -> None:
    session.get(tables.Project, sub.project_id, with_for_update=True, populate_existing=True)
    session.refresh(sub, with_for_update=True)
    if sub.status not in READY:
        raise MergeRequestError(f"bài nộp ở trạng thái {sub.status}, chưa mở MR được")
    sub.status = "mr_opening"
    sub.mr_error = None
    queue.enqueue(session, "mr", {"submission_id": sub.id, "account_id": account.id})
    audit.record(session, account, "mr.request", "submission", sub.id)


def opening_failed(session: Session, sub_id: int, message: str) -> None:
    sub = session.get(tables.Submission, sub_id)
    if sub is not None and sub.status == "mr_opening":
        sub.status = ready_status(sub)
        sub.mr_error = message[:500]


def open_merge_request(
    session: Session,
    sub_id: int,
    host: GitHost | None,
    proposer: tables.Account | None = None,
) -> None:
    sub = session.get(tables.Submission, sub_id, with_for_update=True, populate_existing=True)
    if sub is None or sub.status not in {*READY, "mr_opening"}:
        raise MergeRequestError("bài nộp chưa ở trạng thái được mở MR")
    if sub.verdict not in OPENABLE:
        raise MergeRequestError("chỉ mở MR khi verdict là PASS hoặc PASS_WITH_WARNINGS")
    if host is None:
        raise MergeRequestError("dự án chưa cấu hình kho Git")
    if any(
        f.severity == "blocker" and not f.demoted for f in load_findings(session, sub.id, sub.round)
    ):
        raise MergeRequestError("còn phát hiện chặn")
    _files(session, sub)
    try:
        base = host.snapshot()
        segments, _ = load_segments(session, _raw_ids(session, sub.id))
        renamed = renumber(session, sub, ids_from_paths(base.paths), {s.id: s for s in segments})
        files = _files(session, sub)
        branch = f"kb-draft/s{sub.id}-{secrets.token_hex(4)}"
        message = f"kb: chuẩn hóa bài nộp #{sub.id} ({sub.title})"
        commit = host.propose(branch, base.sha, files, message)
        findings = load_findings(session, sub.id, sub.round)
        review = host.open_review(
            branch,
            f"[kb-draft] {sub.title}",
            description(sub, findings, commit.sha, proposer, renamed),
            LABELS,
        )
    except GitHostError as exc:
        raise MergeRequestError(explain(exc, "mở MR")) from exc
    sub.branch, sub.mr_iid, sub.mr_url, sub.status = branch, review.number, review.url, "mr_opened"
    sub.mr_sha, sub.mr_error = commit.sha, None
    audit.record(
        session,
        proposer,
        "mr.open",
        "submission",
        sub.id,
        branch=branch,
        commit=commit.sha,
        base=commit.base_sha,
        renamed=renamed,
    )


def _state(host: GitHost, number: int) -> str | None:
    try:
        return host.review_state(number).state
    except GitHostError:
        return None


def _why_blocked(host: GitHost, number: int) -> str:
    try:
        reason = host.why_blocked(number)
    except GitHostError:
        reason = None
    if reason == CONFLICT:
        return REOPEN
    return reason or "Git chưa cho merge MR này, mở MR trên Git để xem lý do"


def _refusal(host: GitHost, number: int, status: int | None) -> str:
    if status == 401 and not host.token_alive():
        return SIGN_IN_AGAIN
    if status in {405, 406, 422}:
        return _why_blocked(host, number)
    known = {
        401: f"Tài khoản Git của bạn chưa được merge vào nhánh {host.base_branch}",
        403: "Token hoặc tài khoản Git của bạn thiếu quyền merge ở kho này",
        404: "Không thấy MR hoặc kho bằng token của bạn",
        409: "Nội dung trên Git đã khác bản đã kiểm, nên ứng dụng không merge. Xem lại MR trên Git",
    }
    return known.get(status or 0, UNSTABLE)


def merge(
    session: Session, sub_id: int, account: tables.Account, host: GitHost | None
) -> tables.Submission:
    sub = session.get_one(tables.Submission, sub_id, with_for_update=True, populate_existing=True)
    if sub.status == "merged":
        return sub
    if sub.status != "mr_opened" or sub.mr_iid is None or host is None:
        raise MergeRequestError("Lô chưa có MR đang mở để merge")
    if sub.mr_sha is None:
        raise MergeRequestError("MR này mở từ trước khi nâng cấp, hãy merge trên Git")
    by: tables.Account | None = account
    try:
        host.merge_review(sub.mr_iid, sub.mr_sha)
    except GitHostError as exc:
        if _state(host, sub.mr_iid) != "merged":
            raise MergeRequestError(_refusal(host, sub.mr_iid, exc.status)) from exc
        by = account if exc.status is None or exc.status >= 500 else None
    sub.status, sub.mr_error, sub.merged_at = "merged", None, now()
    sub.merger = by
    action = "mr.merge" if by else "mr.already_merged"
    audit.record(session, account, action, "submission", sub.id, commit=sub.mr_sha)
    session.flush()
    return sub


def _back_to_ready(sub: tables.Submission, reason: str | None) -> None:
    sub.status = ready_status(sub)
    sub.mr_iid = sub.mr_url = sub.mr_sha = None
    sub.mr_error = reason


def _merged_elsewhere(session: Session, sub: tables.Submission, account: tables.Account) -> None:
    sub.status, sub.mr_error, sub.merged_at = "merged", None, now()
    audit.record(session, account, "mr.synced", "submission", sub.id, state="merged")


def sync_review(
    session: Session, sub_id: int, account: tables.Account, host: GitHost | None
) -> str:
    sub = session.get(tables.Submission, sub_id, with_for_update=True, populate_existing=True)
    if sub is None or sub.mr_iid is None or host is None:
        raise MergeRequestError("Lô chưa có MR")
    try:
        state = host.review_state(sub.mr_iid).state
    except GitHostError as exc:
        raise MergeRequestError(explain(exc, "đọc MR")) from exc
    if state == "merged" and sub.status != "merged":
        _merged_elsewhere(session, sub, account)
    if state == "closed" and sub.status == "mr_opened":
        _back_to_ready(sub, "MR đã bị đóng trên Git mà chưa merge, có thể đề xuất lại")
        audit.record(session, account, "mr.synced", "submission", sub.id, state="closed")
    return state


def withdraw(
    session: Session, sub_id: int, account: tables.Account, host: GitHost | None
) -> tables.Submission:
    sub = session.get_one(tables.Submission, sub_id, with_for_update=True, populate_existing=True)
    if sub.status != "mr_opened" or sub.mr_iid is None:
        raise MergeRequestError("Lô không có MR đang chờ duyệt")
    state = _state(host, sub.mr_iid) if host else None
    if state == "merged":
        _merged_elsewhere(session, sub, account)
        return sub
    url, left_open = sub.mr_url, state != "closed"
    if host and state == "open":
        with contextlib.suppress(GitHostError):
            host.close_review(sub.mr_iid)
            left_open = False
    warning = "Đã rút đề xuất, nhưng MR trên Git có thể vẫn mở. Hãy tự đóng: "
    _back_to_ready(sub, f"{warning}{url}" if left_open else None)
    audit.record(
        session, account, "mr.withdraw", "submission", sub.id, url=url, left_open=left_open
    )
    return sub
