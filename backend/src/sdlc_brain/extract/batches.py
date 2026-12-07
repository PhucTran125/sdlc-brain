from __future__ import annotations

from typing import Any

from pydantic import BaseModel, create_model

from ..core.models import Actor, Entity, Feature, Process, Question, Rule, Term, TestCase
from ..llm.schema import strict_schema

KIND_CLASSES: dict[str, type[BaseModel]] = {
    "TERM": Term,
    "ACT": Actor,
    "ENT": Entity,
    "PROC": Process,
    "RULE": Rule,
    "Q": Question,
    "FEAT": Feature,
    "TC": TestCase,
}

PHASES: list[list[str]] = [["TERM", "ACT", "ENT", "PROC", "RULE", "Q"], ["FEAT"], ["TC"]]

CODE_FIELDS = frozenset({"id", "status", "match", "score"})


def batch_model(kind: str) -> type[BaseModel]:
    cls = KIND_CLASSES[kind]
    return create_model(f"{cls.__name__}Batch", items=(list[cls], ...))  # type: ignore[valid-type]


def batch_schema(kind: str) -> dict[str, Any]:
    return strict_schema(batch_model(kind), hide=CODE_FIELDS)
