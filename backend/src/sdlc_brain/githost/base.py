"""Giao diện Git host. Mọi lệnh ghi chỉ được phép trong thư mục kb/ (P03)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

ALLOWED_ROOT = "kb/"
ReviewState = Literal["open", "merged", "closed"]


class GitHostError(Exception):
    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class Review:
    number: int
    url: str
    state: ReviewState = "open"


@dataclass(frozen=True)
class Commit:
    sha: str
    base_sha: str


class GitHost(Protocol):
    base_branch: str

    def list_files(self, prefix: str) -> list[str]: ...

    def create_branch(self, name: str) -> str: ...

    def commit_files(self, branch: str, files: dict[str, str], message: str) -> Commit: ...

    def open_review(
        self, branch: str, title: str, description: str, labels: list[str]
    ) -> Review: ...

    def review_state(self, number: int) -> Review: ...

    def merge_review(self, number: int, sha: str) -> str: ...

    def why_blocked(self, number: int) -> str | None: ...

    def token_alive(self) -> bool: ...


CONFLICT = "MR có xung đột với nhánh gốc, cần xử lý trên Git"
APPROVAL = "MR còn thiếu phê duyệt hoặc kiểm tra bắt buộc trên Git"
CHECKING = "Git đang kiểm MR, thử lại sau vài giây"
DRAFT = "MR đang để là bản nháp trên Git"


def check_paths(files: dict[str, str]) -> None:
    for path in files:
        parts = path.split("/")
        if not path.startswith(ALLOWED_ROOT) or ".." in parts or path.startswith("/"):
            raise GitHostError(f"đường dẫn ngoài {ALLOWED_ROOT}: {path}")


def ids_from_paths(paths: list[str]) -> set[str]:
    return {p.rsplit("/", 1)[-1].removesuffix(".md") for p in paths if p.endswith(".md")}
