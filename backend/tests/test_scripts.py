import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2] / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("message", "ok"),
    [
        ("feat(guard): thêm tiêu chí A12", True),
        ("fix: sửa lỗi quote", True),
        ("feat!: đổi API", True),
        ("Merge branch 'develop'", True),
        ("sửa lung tung", False),
        ("feat:thiếu cách", False),
        ("", False),
    ],
)
def test_conventional_commit_check(message, ok):
    assert load("check_commit_msg").valid(message) is ok


def test_coverage_gate(tmp_path):
    gate = load("check_coverage")

    def report(total, core):
        return {
            "totals": {"percent_covered": total},
            "files": {
                "src/sdlc_brain/guard/a.py": {
                    "summary": {"covered_lines": core, "num_statements": 100}
                },
                "src/sdlc_brain/api/b.py": {"summary": {"covered_lines": 0, "num_statements": 10}},
            },
        }

    good, low_core, low_total = (tmp_path / n for n in ("g.json", "c.json", "t.json"))
    good.write_text(json.dumps(report(90, 85)))
    low_core.write_text(json.dumps(report(90, 70)))
    low_total.write_text(json.dumps(report(50, 95)))
    assert gate.main(str(good)) == 0
    assert gate.main(str(low_core)) == 1
    assert gate.main(str(low_total)) == 1
