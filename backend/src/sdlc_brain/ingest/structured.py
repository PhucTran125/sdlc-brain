"""Tách JSON/YAML/OpenAPI thành đoạn theo cấu trúc (không theo dòng) để quote kiểm được."""

from __future__ import annotations

import yaml
from yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode

from ..core.segment import Segment
from ..core.text import normalize

SEP = " › "
MAX_LEAF_KEYS = 12


class _Collector:
    def __init__(self, raw: str, start: int) -> None:
        self.raw = raw
        self.counter = start
        self.out: list[Segment] = []

    def emit(self, path: list[str], text: str, node: Node) -> None:
        body = normalize(text)
        if not body:
            return
        first, last = node.start_mark.line + 1, node.end_mark.line + 1
        self.out.append(
            Segment(
                id=f"S-{self.counter:04d}",
                raw=self.raw,
                order=len(self.out),
                kind="paragraph",
                text=body,
                line_start=first,
                line_end=max(first, last),
                heading_path=path[:-1],
                where=f"dòng {first}",
            )
        )
        self.counter += 1


def _is_scalar(node: Node) -> bool:
    return isinstance(node, ScalarNode)


def _scalar_pairs(node: MappingNode) -> list[str]:
    return [f"{k.value}: {v.value}" for k, v in node.value]


def _walk_mapping(node: MappingNode, path: list[str], col: _Collector) -> None:
    flat = [(k, v) for k, v in node.value if _is_scalar(v) and "\n" not in str(v.value)]
    if flat:
        pairs = "; ".join(f"{k.value}: {v.value}" for k, v in flat[:MAX_LEAF_KEYS])
        col.emit(path, f"{SEP.join(path)}: {pairs}", node)
    for key, value in node.value:
        if not _is_scalar(value) or "\n" in str(value.value):
            _walk(value, [*path, str(key.value)], col)


def _walk(node: Node, path: list[str], col: _Collector) -> None:
    label = SEP.join(path)
    if isinstance(node, ScalarNode):
        for line in str(node.value).split("\n"):
            col.emit(path, f"{label}: {line}", node)
    elif isinstance(node, MappingNode):
        _walk_mapping(node, path, col)
    elif isinstance(node, SequenceNode):
        if all(_is_scalar(v) for v in node.value):
            col.emit(path, f"{label}: " + ", ".join(str(v.value) for v in node.value), node)
            return
        for index, value in enumerate(node.value):
            _walk(value, [*path, f"[{index}]"], col)


def structured_segments(raw: str, text: str, start: int) -> list[Segment]:
    root = yaml.compose(text)
    if root is None:
        return []
    col = _Collector(raw, start)
    _walk(root, [raw], col)
    return col.out
