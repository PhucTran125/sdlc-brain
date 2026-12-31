"""Adapter GitLab (REST v4)."""

from __future__ import annotations

from urllib.parse import quote

import httpx

from .base import (
    APPROVAL,
    CHECKING,
    CONFLICT,
    DRAFT,
    MOVED,
    WRITE_SECONDS,
    Base,
    Commit,
    GitHostError,
    Review,
    ReviewState,
    check_paths,
)
from .http import Api

STATES: dict[str, ReviewState] = {"opened": "open", "merged": "merged", "closed": "closed"}
PAGE = 100
PIPELINE = "Pipeline của MR chưa đạt hoặc đang chạy"
BLOCKED = {
    "conflict": CONFLICT,
    "need_rebase": CONFLICT,
    "not_approved": APPROVAL,
    "requested_changes": APPROVAL,
    "ci_must_pass": PIPELINE,
    "ci_still_running": PIPELINE,
    "checking": CHECKING,
    "unchecked": CHECKING,
    "preparing": CHECKING,
    "approvals_syncing": CHECKING,
    "draft_status": DRAFT,
    "discussions_not_resolved": "MR còn thảo luận chưa đóng trên Git",
    "not_open": "MR không còn mở trên Git",
}


class GitLabHost:
    def __init__(
        self,
        base_url: str,
        project: str,
        token: str,
        base_branch: str,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_branch = base_branch
        self.root = f"/api/v4/projects/{quote(project, safe='')}"
        self.api = Api(base_url, {"PRIVATE-TOKEN": token}, transport)

    def _base_sha(self) -> str:
        data = self.api.call(
            "GET", f"{self.root}/repository/branches/{quote(self.base_branch, safe='')}"
        )
        return str(data["commit"]["id"])

    def _tree(self, prefix: str, ref: str) -> list[str]:
        found: list[str] = []
        page = 1
        while True:
            rows = self.api.call(
                "GET",
                f"{self.root}/repository/tree",
                params={
                    "path": prefix.rstrip("/"),
                    "recursive": "true",
                    "ref": ref,
                    "per_page": PAGE,
                    "page": page,
                },
            )
            found += [r["path"] for r in rows if r["type"] == "blob"]
            if len(rows) < PAGE:
                return found
            page += 1

    def _files_at(self, prefix: str, sha: str) -> list[str]:
        try:
            return self._tree(prefix, sha)
        except GitHostError as exc:
            if exc.status == 404:
                return []
            raise

    def list_files(self, prefix: str) -> list[str]:
        return self._files_at(prefix, self._base_sha())

    def snapshot(self) -> Base:
        sha = self._base_sha()
        return Base(sha=sha, paths=self._files_at("kb", sha))

    def propose(self, branch: str, base_sha: str, files: dict[str, str], message: str) -> Commit:
        check_paths(files)
        actions = [
            {"action": "create", "file_path": path, "content": content}
            for path, content in sorted(files.items())
        ]
        data = self.api.request(
            "POST",
            f"{self.root}/repository/commits",
            attempts=1,
            timeout=WRITE_SECONDS,
            json={
                "branch": branch,
                "start_sha": base_sha,
                "commit_message": message,
                "actions": actions,
            },
        ).json()
        if data.get("parent_ids") != [base_sha]:
            raise GitHostError(MOVED, plain=True)
        return Commit(sha=str(data["id"]), base_sha=base_sha)

    def open_review(self, branch: str, title: str, description: str, labels: list[str]) -> Review:
        data = self.api.call(
            "POST",
            f"{self.root}/merge_requests",
            json={
                "source_branch": branch,
                "target_branch": self.base_branch,
                "title": title,
                "description": description,
                "labels": ",".join(labels),
                "remove_source_branch": True,
            },
        )
        return Review(number=int(data["iid"]), url=str(data["web_url"]))

    def review_state(self, number: int) -> Review:
        data = self.api.call("GET", f"{self.root}/merge_requests/{number}")
        state = STATES.get(str(data["state"]))
        if state is None:
            raise GitHostError(f"trạng thái MR lạ: {data['state']}")
        return Review(number=number, url=str(data["web_url"]), state=state)

    def close_review(self, number: int) -> None:
        self.api.call("PUT", f"{self.root}/merge_requests/{number}", json={"state_event": "close"})

    def merge_review(self, number: int, sha: str) -> str:
        data = self.api.request(
            "PUT",
            f"{self.root}/merge_requests/{number}/merge",
            attempts=1,
            json={"sha": sha, "should_remove_source_branch": True},
        ).json()
        if data.get("state") != "merged":
            raise GitHostError("GitLab chưa xác nhận đã merge")
        return str(data.get("merge_commit_sha") or sha)

    def why_blocked(self, number: int) -> str | None:
        data = self.api.call("GET", f"{self.root}/merge_requests/{number}")
        return BLOCKED.get(str(data.get("detailed_merge_status")))

    def token_alive(self) -> bool:
        return self.api.alive("/api/v4/user")
