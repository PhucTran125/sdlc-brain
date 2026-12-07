"""Chuyển mô hình Pydantic thành JSON schema phẳng, hợp với structured outputs.

Làm phẳng: gộp $defs/$ref, bỏ title/default, đặt additionalProperties=false.
Không hỗ trợ schema đệ quy (báo lỗi), vì structured outputs của Claude không nhận.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from .errors import ConfigError

_DROP = {"title", "default", "$defs"}


def strict_schema(model: type[BaseModel]) -> dict[str, Any]:
    raw = model.model_json_schema()
    defs: dict[str, Any] = raw.get("$defs", {})

    def walk(node: Any, stack: tuple[str, ...]) -> Any:
        if isinstance(node, list):
            return [walk(x, stack) for x in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            name = node["$ref"].rsplit("/", 1)[-1]
            if name in stack:
                raise ConfigError(f"schema đệ quy không được hỗ trợ: {name}")
            return walk(defs[name], (*stack, name))
        out: dict[str, Any] = {}
        for k, v in node.items():
            if k in _DROP:
                continue
            if k == "properties":  # tên trường có thể trùng "title"/"default": không được bỏ
                out[k] = {pk: walk(pv, stack) for pk, pv in v.items()}
            else:
                out[k] = walk(v, stack)
        if out.get("type") == "object":
            out["additionalProperties"] = False
        return out

    return walk(raw, ())  # type: ignore[no-any-return]
