from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel

Severity = Literal["blocker", "warning"]
Method = Literal["machine", "llm"]
FixBy = Literal["extractor", "ba"]


class Finding(BaseModel):
    criterion: str
    severity: Severity
    method: Method = "machine"
    item: str | None = None
    feature: str | None = None
    message: str
    quote: str | None = None
    segment_id: str | None = None
    suggested_fix: str | None = None
    fix_by: FixBy = "extractor"
    demoted: bool = False
    confidence: Literal["high", "medium", "low"] | None = None
    evidence: dict[str, Any] = {}
