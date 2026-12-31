"""Adapter GitHub (REST)."""

from __future__ import annotations

import contextlib
from typing import Any

import httpx

from .base import (
    APPROVAL,
    CHECKING,
    CONFLICT,
    DRAFT,
    WRITE_SECONDS,
    Base,
    Commit,
    GitHostError,
    Review,
    ReviewState,
    check_paths,
)
from .http import Api

BLOCKED = {
    "dirty": CONFLICT,
    "behind": CONFLICT,
    "blocked": APPROVAL,
    "draft": DRAFT,
    "unknown": CHECKING,
}


class GitHubHost:
    def __init__(
        self,
        repo: str,
        token: str,
        base_branch: str,
        base_url: str = "https://api.github.com",
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_branch = base_branch
        self.root = f"/repos/{repo}"
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        self.api = Api(base_url, headers, transport)

    def _head(self, branch: str) -> str:
        data = self.api.call("GET", f"{self.root}/git/ref/heads/{branch}")
        return str(data["object"]["sha"])

    def _tree_of(self, sha: str) -> str:
        return str(self.api.call("GET", f"{self.root}/git/commits/{sha}")["tree"]["sha"])

    def _files_at(self, prefix: str, sha: str) -> list[str]:
        data = self.api.call("GET", f"{self.root}/git/trees/{sha}", params={"recursive": "1"})
        return [
            t["path"]
            for t in data["tree"]
            if t["type"] == "blob" and t["path"].startswith(prefix.rstrip("/") + "/")
        ]

    def list_files(self, prefix: str) -> list[str]:
        return self._files_at(prefix, self._head(self.base_branch))

    def snapshot(self) -> Base:
        sha = self._head(self.base_branch)
        return Base(sha=sha, paths=self._files_at("kb", sha))

    def propose(self, branch: str, base_sha: str, files: dict[str, str], message: str) -> Commit:
        check_paths(files)
        entries: list[dict[str, Any]] = [
            {"path": p, "mode": "100644", "type": "blob", "content": c}
            for p, c in sorted(files.items())
        ]
        tree = self.api.call(
            "POST",
            f"{self.root}/git/trees",
            timeout=WRITE_SECONDS,
            json={"base_tree": self._tree_of(base_sha), "tree": entries},
        )
        commit = self.api.call(
            "POST",
            f"{self.root}/git/commits",
            json={"message": message, "tree": tree["sha"], "parents": [base_sha]},
        )
        self.api.request(
            "POST",
            f"{self.root}/git/refs",
            attempts=1,
            json={"ref": f"refs/heads/{branch}", "sha": commit["sha"]},
        )
        return Commit(sha=str(commit["sha"]), base_sha=base_sha)

    def open_review(self, branch: str, title: str, description: str, labels: list[str]) -> Review:
        data = self.api.call(
            "POST",
            f"{self.root}/pulls",
            json={"title": title, "head": branch, "base": self.base_branch, "body": description},
        )
        if labels:
            with contextlib.suppress(GitHostError):
                self.api.call(
                    "POST", f"{self.root}/issues/{data['number']}/labels", json={"labels": labels}
                )
        return Review(number=int(data["number"]), url=str(data["html_url"]))

    def review_state(self, number: int) -> Review:
        data = self.api.call("GET", f"{self.root}/pulls/{number}")
        state: ReviewState = (
            "merged" if data.get("merged") else ("open" if data["state"] == "open" else "closed")
        )
        return Review(number=number, url=str(data["html_url"]), state=state)

    def close_review(self, number: int) -> None:
        self.api.call("PATCH", f"{self.root}/pulls/{number}", json={"state": "closed"})

    def merge_review(self, number: int, sha: str) -> str:
        data = self.api.request(
            "PUT", f"{self.root}/pulls/{number}/merge", attempts=1, json={"sha": sha}
        ).json()
        if not data.get("merged"):
            raise GitHostError("GitHub chưa xác nhận đã merge")
        return str(data["sha"])

    def why_blocked(self, number: int) -> str | None:
        data = self.api.call("GET", f"{self.root}/pulls/{number}")
        return BLOCKED.get(str(data.get("mergeable_state")))

    def token_alive(self) -> bool:
        return self.api.alive("/user")
