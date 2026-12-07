"""Kiểm thông điệp commit theo Conventional Commits (tiêu đề dòng đầu)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

TYPES = "feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert"
PATTERN = re.compile(rf"^({TYPES})(\([a-z0-9_,\-]+\))?!?: \S.{{0,100}}$")


def valid(message: str) -> bool:
    first = message.strip().splitlines()[0] if message.strip() else ""
    return bool(PATTERN.match(first)) or first.startswith(("Merge ", "Revert "))


def main(path: str) -> int:
    message = Path(path).read_text(encoding="utf-8")
    if valid(message):
        return 0
    print("Thông điệp commit phải theo Conventional Commits, ví dụ: feat(guard): thêm tiêu chí A12")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
