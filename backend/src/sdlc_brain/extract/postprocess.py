"""Hậu xử lý sau LLM: kiểm quote, loại câu không xác minh được, khử trùng theo hạng nguồn."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from ..core.models import Claim, Feature, Item, Process, verify_claims
from ..core.segment import Segment
from ..core.text import normalize


@dataclass(frozen=True)
class Rejection:
    item_key: str
    item_title: str
    reason: str
    text: str


def _is_optional(model: BaseModel, name: str) -> bool:
    return model.__class__.model_fields[name].default is None


def _prune_list(items: list[Any], owner: Item, rejected: list[Rejection]) -> list[Any]:
    kept: list[Any] = []
    for element in items:
        if isinstance(element, Claim):
            if element.verified:
                kept.append(element)
            else:
                rejected.append(Rejection(owner.key, owner.title, "claim_unverified", element.text))
        elif isinstance(element, BaseModel):
            if _prune(element, owner, rejected):
                kept.append(element)
        else:
            kept.append(element)
    return kept


def _prune_field(model: BaseModel, name: str, owner: Item, rejected: list[Rejection]) -> bool:
    value = getattr(model, name)
    if isinstance(value, Claim):
        if value.verified:
            return True
        rejected.append(Rejection(owner.key, owner.title, "claim_unverified", value.text))
        if _is_optional(model, name):
            setattr(model, name, None)
            return True
        return False
    if isinstance(value, list):
        setattr(model, name, _prune_list(value, owner, rejected))
    elif isinstance(value, BaseModel):
        return _prune(value, owner, rejected)
    return True


def _prune(model: BaseModel, owner: Item, rejected: list[Rejection]) -> bool:
    names = list(model.__class__.model_fields)
    return all([_prune_field(model, name, owner, rejected) for name in names])


def _viable(item: Item) -> bool:
    if isinstance(item, Process):
        return bool(item.steps)
    if isinstance(item, Feature):
        item.acceptance = [ac for ac in item.acceptance if ac.given and ac.then]
    return True


def sanitize(items: list[Item], segments: dict[str, Segment]) -> tuple[list[Item], list[Rejection]]:
    verify_claims(items, segments)
    rejected: list[Rejection] = []
    kept: list[Item] = []
    for item in items:
        if _prune(item, item, rejected) and _viable(item):
            kept.append(item)
        else:
            rejected.append(Rejection(item.key, item.title, "item_dropped", item.title))
    return kept, rejected


def _best_rank(item: Item, segments: dict[str, Segment], ranks: dict[str, int]) -> int:
    claims = item.claims()
    values = [ranks.get(segments[c.segment_id].raw, 3) for c in claims if c.segment_id in segments]
    return min(values, default=9)


def dedupe(
    items: list[Item], segments: dict[str, Segment], ranks: dict[str, int]
) -> tuple[list[Item], list[Rejection]]:
    best: dict[tuple[str, str], Item] = {}
    alias: dict[str, str] = {}
    rejected: list[Rejection] = []
    for item in items:
        signature = (item.type, normalize(item.title).casefold())
        current = best.get(signature)
        if current is None:
            best[signature] = item
            continue
        rank_new = _best_rank(item, segments, ranks)
        rank_old = _best_rank(current, segments, ranks)
        keep, drop = (item, current) if rank_new < rank_old else (current, item)
        best[signature] = keep
        alias[drop.key] = keep.key
        rejected.append(Rejection(drop.key, drop.title, "duplicate", keep.key))
    kept = [i for i in items if best[(i.type, normalize(i.title).casefold())] is i]

    def retarget(refs: list[str]) -> list[str]:
        out = []
        for ref in refs:
            base, sep, suffix = ref.partition("#")
            out.append(alias.get(base, base) + sep + suffix)
        return out

    for item in kept:
        item.remap(retarget)
    return kept, rejected
