import json

from sdlc_brain.cli import main
from sdlc_brain.evalset import evaluate
from sdlc_brain.evalset.qualify import current_state, record, state_for
from sdlc_brain.guard import GuardConfig
from sdlc_brain.llm.fake import FakeProvider
from sdlc_brain.llm.profile import Capabilities, Profile


def test_eval_cli_machine_only_writes_reports(tmp_path, capsys):
    code = main(["eval", "--machine-only", "--out", str(tmp_path)])
    assert code == 0
    data = json.loads((tmp_path / "eval-machine.json").read_text(encoding="utf-8"))
    assert data["recall_blocker"]["machine"] == 1.0 and data["recall_blocker"]["llm"] is None
    assert "chưa đo" in (tmp_path / "eval-machine.md").read_text(encoding="utf-8")


def real_like_profile():
    return Profile(
        name="claude-test",
        adapter="anthropic",
        model="m",
        capabilities=Capabilities(),
    )


def empty_findings(request):
    return json.dumps({"findings": []})


def test_fake_provider_never_qualifies():
    report = evaluate(GuardConfig(), FakeProvider(empty_findings))
    assert state_for(report) == "shadow"


def test_low_recall_model_stays_shadow_even_if_measured():
    provider = FakeProvider(empty_findings, profile=real_like_profile())
    report = evaluate(GuardConfig(), provider)
    assert report.measured_by_model and state_for(report) == "shadow"


def test_qualification_row_roundtrip(db):
    provider = FakeProvider(empty_findings, profile=real_like_profile())
    report = evaluate(GuardConfig(), provider)
    assert current_state(db, "claude-test", "guard_llm", "guard-v1") == "unverified"
    record(db, "claude-test", "guard_llm", "guard-v1", "gate0-v1", report)
    assert current_state(db, "claude-test", "guard_llm", "guard-v1") == "shadow"
