import json
from pathlib import Path

import pytest

from sdlc_brain.cli import main
from sdlc_brain.core.render import parse_frontmatter

SAMPLES = Path(__file__).parents[2] / "samples" / "synthetic"


@pytest.fixture
def run_out(tmp_path):
    code = main(
        [
            "run",
            str(SAMPLES / "intake.md"),
            "--replay",
            str(SAMPLES / "replay.json"),
            "--out",
            str(tmp_path),
        ]
    )
    return code, tmp_path


def test_cli_run_end_to_end(run_out):
    code, out = run_out
    assert code == 0
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert report["verdict"] == "PASS_WITH_WARNINGS"
    assert report["metrics"]["quotes_verified_ratio"] == 1.0
    assert report["metrics"]["ac_with_tc_ratio"] == 1.0


def test_every_item_file_is_valid_and_traceable(run_out):
    _, out = run_out
    files = sorted((out / "kb").rglob("*.md"))
    assert len(files) == 9
    for path in files:
        data, body = parse_frontmatter(path.read_text(encoding="utf-8"))
        assert path.stem == data["id"] and body.strip()
        if data["type"] != "TC":
            assert data["source"] and all(s["match"] == "exact" for s in data["source"])


def test_cli_fails_on_broken_replay(tmp_path):
    replay = json.loads((SAMPLES / "replay.json").read_text(encoding="utf-8"))
    rule = next(e for e in replay if "loại RULE" in e["when"])
    rule["response"]["items"][0]["statement"]["quote"] = "khách hợp đồng khung không cần duyệt"
    replay.append({"when": "lượt SỬA", "response": {"items": []}})
    broken = tmp_path / "broken.json"
    broken.write_text(json.dumps(replay, ensure_ascii=False), encoding="utf-8")
    code = main(
        ["run", str(SAMPLES / "intake.md"), "--replay", str(broken), "--out", str(tmp_path / "o")]
    )
    assert code == 3
    report = json.loads((tmp_path / "o" / "report.json").read_text(encoding="utf-8"))
    assert report["verdict"] == "ESCALATED"


def test_llm_guard_flag_runs_guard_provider(tmp_path, monkeypatch):
    from sdlc_brain import cli
    from sdlc_brain.llm.fake import FakeProvider

    seen = []

    def respond(request):
        seen.append(request.user)
        return json.dumps({"findings": []})

    monkeypatch.setattr(cli, "_guard_provider", lambda args: FakeProvider(respond))
    code = main(
        [
            "run",
            str(SAMPLES / "intake.md"),
            "--replay",
            str(SAMPLES / "replay.json"),
            "--llm-guard",
            "--out",
            str(tmp_path),
        ]
    )
    assert code == 0 and len(seen) == 5
