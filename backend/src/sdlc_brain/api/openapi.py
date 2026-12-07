"""Xuất đặc tả OpenAPI 3.1 ra docs/openapi.json (nguồn cho client TypeScript và test hợp đồng)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine

from ..settings import Settings
from .app import create_app

DEFAULT_PATH = Path(__file__).parents[4] / "docs" / "openapi.json"


def build_spec() -> dict[str, Any]:
    engine = create_engine("postgresql+psycopg://spec:spec@localhost/spec")
    app = create_app(Settings(guard_config=None), engine=engine, providers=None)
    spec: dict[str, Any] = app.openapi()
    return spec


def render(spec: dict[str, Any]) -> str:
    return json.dumps(spec, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    target = Path(args[0]) if args else DEFAULT_PATH
    target.write_text(render(build_spec()), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
