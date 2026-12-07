"""Kiểm ngưỡng coverage: tổng >= 60%, phần lõi (extractor, guard, kiểm quote) >= 80%."""

from __future__ import annotations

import json
import sys
from pathlib import Path

TOTAL_MIN = 60.0
CORE_MIN = 80.0
CORE = ("sdlc_brain/extract/", "sdlc_brain/guard/", "sdlc_brain/core/quote.py")


def percent(files: dict[str, dict[str, dict[str, int]]], prefixes: tuple[str, ...]) -> float:
    covered = statements = 0
    for name, data in files.items():
        if name.replace("\\", "/").split("src/")[-1].startswith(prefixes):
            covered += data["summary"]["covered_lines"]
            statements += data["summary"]["num_statements"]
    return 100.0 * covered / statements if statements else 0.0


def main(path: str) -> int:
    report = json.loads(Path(path).read_text(encoding="utf-8"))
    total = report["totals"]["percent_covered"]
    core = percent(report["files"], CORE)
    print(f"coverage tổng {total:.1f}% (ngưỡng {TOTAL_MIN}%), lõi {core:.1f}% (ngưỡng {CORE_MIN}%)")
    return 0 if total >= TOTAL_MIN and core >= CORE_MIN else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "backend/coverage.json"))
