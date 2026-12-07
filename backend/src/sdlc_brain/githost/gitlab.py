"""Adapter GitLab (REST v4)."""

from __future__ import annotations

from urllib.parse import quote

import httpx

from .base import Commit, GitHostError, Review, ReviewState, check_paths
from .http import Api

STATES: dict[str, ReviewState] = {"opened": "open", "merged": "merged", "closed": "closed"}
PAGE = 100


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

    def list_files(self, prefix: str) -> list[str]:
        found: list[str] = []
        page = 1
        while True:
            rows = self.api.call(
                "GET",
                f"{self.root}/repository/tree",
                params={
                    "path": prefix.rstrip("/"),
                    "recursive": "true",
                    "ref": self.base_branch,
                    "per_page": PAGE,
                    "page": page,
                },
            )
            found += [r["path"] for r in rows if r["type"] == "blob"]
            if len(rows) < PAGE:
                return found
            page += 1

    def create_branch(self, name: str) -> str:
        sha = self._base_sha()
        self.api.call(
            "POST",
            f"{self.root}/repository/branches",
            params={"branch": name, "ref": self.base_branch},
        )
        return sha

    def commit_files(self, branch: str, files: dict[str, str], message: str) -> Commit:
        check_paths(files)
        base = self._base_sha()
        existing = set(self.list_files("kb"))
        actions = [
            {
                "action": "update" if path in existing else "create",
                "file_path": path,
                "content": content,
            }
            for path, content in sorted(files.items())
        ]
        data = self.api.call(
            "POST",
            f"{self.root}/repository/commits",
            json={"branch": branch, "commit_message": message, "actions": actions},
        )
        return Commit(sha=str(data["id"]), base_sha=base)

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
