"""Git host cho kho tri thức: GitLab và GitHub sau một giao diện chung."""

from __future__ import annotations

import os

import httpx

from ..settings import Settings
from .base import ALLOWED_ROOT, Commit, GitHost, GitHostError, Review, check_paths, ids_from_paths
from .github import GitHubHost
from .gitlab import GitLabHost


def host_for(
    kind: str,
    project: str | None,
    settings: Settings,
    transport: httpx.BaseTransport | None = None,
) -> GitHost | None:
    if kind == "none" or not project:
        return None
    token = os.environ.get(settings.git_credential_env)
    if not token:
        raise GitHostError(f"thiếu biến môi trường {settings.git_credential_env}")
    if kind == "gitlab":
        return GitLabHost(
            settings.git_base_url or "https://gitlab.com",
            project,
            token,
            settings.git_base_branch,
            transport,
        )
    if kind == "github":
        return GitHubHost(
            project,
            token,
            settings.git_base_branch,
            settings.git_base_url or "https://api.github.com",
            transport,
        )
    raise GitHostError(f"Git host không hỗ trợ: {kind}")


__all__ = [
    "ALLOWED_ROOT",
    "Commit",
    "GitHost",
    "GitHostError",
    "GitHubHost",
    "GitLabHost",
    "Review",
    "check_paths",
    "host_for",
    "ids_from_paths",
]
