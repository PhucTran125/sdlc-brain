"""Lệnh `kb`: chạy pipeline cục bộ không cần DB."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core.segment import Segment
from .extract import Extractor
from .guard import load_guard_config
from .ingest import kind_of, read_bytes, source_rank
from .llm import LLMProvider, build_provider, load_config
from .llm.cache import CachedProvider, FileCache
from .llm.replay import replay_provider
from .pipeline import run_pipeline

EXIT_BY_VERDICT = {"PASS": 0, "PASS_WITH_WARNINGS": 0, "FAIL": 2, "ESCALATED": 3}


def _provider(args: argparse.Namespace) -> LLMProvider:
    if args.replay:
        return replay_provider(Path(args.replay))
    config = load_config(args.llm_config)
    provider = build_provider(config.profile_for("extractor"), config)
    if args.cache:
        return CachedProvider(provider, FileCache(Path(args.cache)), version="cli")
    return provider


def _write(out: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


def run(args: argparse.Namespace) -> int:
    segments: list[Segment] = []
    ranks: dict[str, int] = {}
    for name in args.files:
        path = Path(name)
        kind = kind_of(path.name) or "txt"
        segs = read_bytes(kind, path.name, path.read_bytes(), start=len(segments) + 1)
        segments.extend(segs)
        ranks[path.name] = source_rank(path.name)
    result = run_pipeline(
        segments,
        ranks,
        Extractor(_provider(args)),
        load_guard_config(args.guard_config),
        raws=sorted(ranks),
    )
    out = Path(args.out)
    _write(out, result.files)
    (out / "report.json").write_text(
        json.dumps(result.report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out / "report.md").write_text(result.ba_report, encoding="utf-8")
    print(f"{result.verdict}: {len(result.items)} mục, {len(result.findings)} phát hiện -> {out}")
    return EXIT_BY_VERDICT[result.verdict]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kb")
    sub = parser.add_subparsers(dest="command", required=True)
    run_cmd = sub.add_parser("run", help="chuẩn hóa tài liệu thô thành mục KB")
    run_cmd.add_argument("files", nargs="+")
    run_cmd.add_argument("--out", default="out")
    run_cmd.add_argument("--llm-config", default="config/llm.yaml")
    run_cmd.add_argument("--guard-config", default=None)
    run_cmd.add_argument("--replay", default=None)
    run_cmd.add_argument("--cache", default=None)
    run_cmd.set_defaults(handler=run)
    args = parser.parse_args(argv)
    return int(args.handler(args))


if __name__ == "__main__":
    sys.exit(main())
