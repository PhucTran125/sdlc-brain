"""Lệnh `kb`: chạy pipeline cục bộ không cần DB."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .admin_cli import add_commands
from .core.segment import Segment
from .db.session import get_engine, session_scope
from .evalset import evaluate, markdown, scorecard, scorecard_json, scorecard_markdown
from .evalset.qualify import record, state_for
from .extract import Extractor
from .guard import GuardConfig, load_guard_config
from .guard.llm_layer import GUARD_PROMPT_VERSION
from .ingest import kind_of, read_bytes, source_rank
from .llm import LLMProvider, build_provider, load_config
from .llm.cache import CachedProvider, FileCache
from .llm.replay import replay_provider
from .pipeline import run_pipeline
from .pipeline.steps import RunResult

EXIT_BY_VERDICT = {"PASS": 0, "PASS_WITH_WARNINGS": 0, "FAIL": 2, "ESCALATED": 3}


def _provider(args: argparse.Namespace) -> LLMProvider:
    if args.replay:
        return replay_provider(Path(args.replay))
    config = load_config(args.llm_config)
    provider = build_provider(config.profile_for("extractor"), config)
    if args.cache:
        return CachedProvider(provider, FileCache(Path(args.cache)), version="cli")
    return provider


def _guard_provider(args: argparse.Namespace) -> LLMProvider | None:
    if not args.llm_guard:
        return None
    if args.replay:
        return replay_provider(Path(args.replay))
    config = load_config(args.llm_config)
    return build_provider(config.profile_for("guard_llm"), config)


def _write(out: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


def _read_files(names: list[str]) -> tuple[list[Segment], dict[str, int]]:
    segments: list[Segment] = []
    ranks: dict[str, int] = {}
    for name in names:
        path = Path(name)
        kind = kind_of(path.name) or "txt"
        segs = read_bytes(kind, path.name, path.read_bytes(), start=len(segments) + 1)
        segments.extend(segs)
        ranks[path.name] = source_rank(
            path.name,
            kind,
            path.read_text(encoding="utf-8", errors="ignore") if kind in ("md", "txt") else None,
        )
    return segments, ranks


def _write_result(
    out: Path, result: RunResult, segments: list[Segment], guard_cfg: GuardConfig
) -> None:
    _write(out, result.files)
    (out / "report.json").write_text(
        json.dumps(result.report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out / "report.md").write_text(result.ba_report, encoding="utf-8")
    metrics = scorecard(result.items, {s.id: s for s in segments}, guard_cfg)
    (out / "score.json").write_text(
        json.dumps(scorecard_json(metrics), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out / "score.md").write_text(scorecard_markdown(metrics), encoding="utf-8")


def run(args: argparse.Namespace) -> int:
    segments, ranks = _read_files(args.files)
    guard_cfg = load_guard_config(args.guard_config)
    result = run_pipeline(
        segments,
        ranks,
        Extractor(_provider(args)),
        guard_cfg,
        guard_llm=_guard_provider(args),
        raws=sorted(ranks),
    )
    out = Path(args.out)
    _write_result(out, result, segments, guard_cfg)
    print(f"{result.verdict}: {len(result.items)} mục, {len(result.findings)} phát hiện -> {out}")
    return EXIT_BY_VERDICT[result.verdict]


def run_agent_mcp(args: argparse.Namespace) -> int:
    from .agent.server import build_server  # noqa: PLC0415
    from .agent.work import WorkSession  # noqa: PLC0415

    segments, ranks = _read_files(args.files)
    guard_cfg = load_guard_config(args.guard_config)
    out = Path(args.out)

    out.mkdir(parents=True, exist_ok=True)

    def save(lot: WorkSession) -> None:
        (out / "nhat-ky.json").write_text(
            json.dumps(lot.log, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        if lot.result is not None:
            _write_result(out, lot.result, segments, guard_cfg)
            decisions = {
                "da_gop": lot.merged,
                "cau_hoi_da_dong": lot.closed,
                "da_gan": lot.linked,
            }
            (out / "gop.json").write_text(
                json.dumps(decisions, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(f"{lot.result.verdict}: {len(lot.result.items)} mục -> {out}", flush=True)

    lot = WorkSession(segments, ranks, guard_cfg, on_change=save)
    server = build_server({args.lot: lot}, {args.lot: args.name})
    print(
        f"Lô {args.lot}: {len(segments)} đoạn, {len(lot.parts)} phần, chờ agent ở http://127.0.0.1:{args.port}/mcp",
        flush=True,
    )
    server.run("streamable-http", host="127.0.0.1", port=args.port)
    return 0


def _eval_provider(args: argparse.Namespace) -> LLMProvider | None:
    if args.machine_only:
        return None
    if args.replay:
        return replay_provider(Path(args.replay))
    config = load_config(args.llm_config)
    return build_provider(config.profile_for("guard_llm"), config)


def run_eval(args: argparse.Namespace) -> int:
    provider = _eval_provider(args)
    report = evaluate(load_guard_config(args.guard_config), provider)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    name = (provider.profile.name if provider else "machine").replace("/", "_")
    (out / f"eval-{name}.json").write_text(
        json.dumps(report.summary(), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out / f"eval-{name}.md").write_text(markdown(report), encoding="utf-8")
    print(markdown(report))
    return 0


def run_qualify(args: argparse.Namespace) -> int:
    config = load_config(args.llm_config)
    provider = build_provider(config.profile_for("guard_llm"), config)
    report = evaluate(load_guard_config(args.guard_config), provider)
    with session_scope(get_engine()) as session:
        row = record(
            session, provider.profile.name, "guard_llm", GUARD_PROMPT_VERSION, "gate0-v1", report
        )
        state = row.state
    print(markdown(report))
    print(f"Trạng thái thẩm định: {state_for(report)}")
    return 0 if state == "enabled" else 4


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
    run_cmd.add_argument(
        "--llm-guard", action="store_true", help="chạy thêm guard LLM (vai trò guard_llm)"
    )
    run_cmd.set_defaults(handler=run)
    agent_cmd = sub.add_parser("agent-mcp", help="bản thử: cho agent của bạn chuẩn hóa tài liệu")
    agent_cmd.add_argument("files", nargs="+")
    agent_cmd.add_argument("--lot", type=int, default=1)
    agent_cmd.add_argument("--name", default="Lô thử")
    agent_cmd.add_argument("--port", type=int, default=8765)
    agent_cmd.add_argument("--out", default="out/agent")
    agent_cmd.add_argument("--guard-config", default=None)
    agent_cmd.set_defaults(handler=run_agent_mcp)
    eval_cmd = sub.add_parser("eval", help="đo guard trên bộ lỗi cài sẵn")
    eval_cmd.add_argument("--out", default="out/eval")
    eval_cmd.add_argument("--llm-config", default="config/llm.yaml")
    eval_cmd.add_argument("--guard-config", default=None)
    eval_cmd.add_argument("--replay", default=None)
    eval_cmd.add_argument("--machine-only", action="store_true")
    eval_cmd.set_defaults(handler=run_eval)
    qualify_cmd = sub.add_parser("qualify", help="thẩm định model guard và ghi vào DB")
    qualify_cmd.add_argument("--llm-config", default="config/llm.yaml")
    qualify_cmd.add_argument("--guard-config", default=None)
    qualify_cmd.set_defaults(handler=run_qualify)
    add_commands(sub)
    args = parser.parse_args(argv)
    return int(args.handler(args))


if __name__ == "__main__":
    sys.exit(main())
