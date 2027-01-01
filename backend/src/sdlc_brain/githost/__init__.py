"""Git host cho kho tri thức: GitLab và GitHub sau một giao diện chung."""

from __future__ import annotations

import httpx

from .base import (
    ALLOWED_ROOT,
    Base,
    Commit,
    GitHost,
    GitHostError,
    Review,
    check_paths,
    ids_from_paths,
)
from .github import GitHubHost
from .gitlab import GitLabHost
from .identity import GitIdentity, TokenRejected, identify


def host_for(
    kind: str,
    base_url: str,
    project: str,
    base_branch: str,
    token: str,
    transport: httpx.BaseTransport | None = None,
) -> GitHost:
    if kind == "gitlab":
        return GitLabHost(base_url, project, token, base_branch, transport)
    if kind == "github":
        return GitHubHost(project, token, base_branch, base_url, transport)
    raise GitHostError(f"Git host không hỗ trợ: {kind}")


__all__ = [
    "ALLOWED_ROOT",
    "Base",
    "Commit",
    "GitHost",
    "GitHostError",
    "GitHubHost",
    "GitIdentity",
    "GitLabHost",
    "Review",
    "TokenRejected",
    "check_paths",
    "host_for",
    "identify",
    "ids_from_paths",
]
