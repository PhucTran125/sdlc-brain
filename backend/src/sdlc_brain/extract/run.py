"""Chạy extractor: chia đoạn theo ngữ cảnh, gọi theo từng pha, kiểm quote, khử trùng."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from functools import partial

from ..core.models import Feature, Item
from ..core.segment import Segment
from ..guard.findings import Finding
from ..llm import LLMProvider, Request, Usage, complete_model
from .batches import PHASES, batch_model, batch_schema
from .postprocess import Rejection, dedupe, sanitize
from .prompts import PROMPT_VERSION, SYSTEM, render_context, render_segments, task_text
from .repair import Answer, merge, plan_targets, repair_kinds, repair_task

CHARS_PER_TOKEN = 3


@dataclass
class ExtractConfig:
    max_tokens: int = 16000
    workers: int = 4
    context_fraction: float = 0.6
    max_repairs: int = 2
    prompt_version: str = PROMPT_VERSION


@dataclass
class ExtractionOutcome:
    items: list[Item] = field(default_factory=list)
    rejections: list[Rejection] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    repairs: int = 0
    calls: int = 0


def chunk_segments(segments: list[Segment], budget_chars: int) -> list[list[Segment]]:
    chunks: list[list[Segment]] = []
    current: list[Segment] = []
    size = 0
    for seg in segments:
        cost = len(seg.text) + 40
        starts_section = seg.kind == "heading" and len(seg.heading_path) <= 1
        if current and size + cost > budget_chars and starts_section:
            chunks.append(current)
            current, size = [], 0
        if current and size + cost > budget_chars * 1.25:
            chunks.append(current)
            current, size = [], 0
        current.append(seg)
        size += cost
    if current:
        chunks.append(current)
    return chunks


def clear_ids(items: list[Item]) -> None:
    for item in items:
        item.id = None
        if isinstance(item, Feature):
            for ac in item.acceptance:
                ac.id = None


def add_prefix(items: list[Item], prefix: str) -> None:
    for item in items:
        item.key = prefix + item.key
        item.remap(lambda refs: [prefix + r for r in refs])


class Extractor:
    def __init__(self, provider: LLMProvider, config: ExtractConfig | None = None) -> None:
        self.provider = provider
        self.config = config or ExtractConfig()

    def run(self, segments: list[Segment], ranks: dict[str, int]) -> ExtractionOutcome:
        outcome = ExtractionOutcome()
        budget = int(
            self.provider.profile.capabilities.context_tokens * self.config.context_fraction
        )
        chunks = chunk_segments(segments, budget * CHARS_PER_TOKEN)
        for index, chunk in enumerate(chunks):
            items = self._extract_chunk(chunk, ranks, outcome)
            if len(chunks) > 1:
                add_prefix(items, f"{index}.")
            outcome.items.extend(items)
        by_id = {s.id: s for s in segments}
        kept, rejected = sanitize(outcome.items, by_id)
        kept, duplicates = dedupe(kept, by_id, ranks)
        outcome.items = kept
        outcome.rejections.extend([*rejected, *duplicates])
        return outcome

    def _extract_chunk(
        self, chunk: list[Segment], ranks: dict[str, int], outcome: ExtractionOutcome
    ) -> list[Item]:
        document = render_segments(chunk, ranks)
        items: list[Item] = []
        for kinds in PHASES:
            known = [(i.key, i.type, i.title) for i in items]
            context = render_context(known)
            with ThreadPoolExecutor(max_workers=self.config.workers) as pool:
                results = list(
                    pool.map(partial(self._call, document=document, context=context), kinds)
                )
            for batch, usage, repairs in results:
                items.extend(batch)
                outcome.usage = outcome.usage + usage
                outcome.repairs += repairs
                outcome.calls += 1
        return items

    def _call(self, kind: str, *, document: str, context: str) -> tuple[list[Item], Usage, int]:
        return self._call_task(kind, document, task_text(kind, context))

    def _call_task(self, kind: str, document: str, task: str) -> tuple[list[Item], Usage, int]:
        request = Request(
            system=SYSTEM,
            cache_prefix=document,
            user=task,
            schema=batch_schema(kind),
            max_tokens=self.config.max_tokens,
        )
        model_cls = batch_model(kind)
        parsed, usage, repairs = complete_model(
            self.provider, request, model_cls, max_repairs=self.config.max_repairs
        )
        items: list[Item] = list(parsed.items)  # type: ignore[attr-defined]
        clear_ids(items)
        return items, usage, repairs

    def repair(
        self,
        items: list[Item],
        segments: list[Segment],
        ranks: dict[str, int],
        findings: list[Finding],
        answers: list[Answer],
    ) -> ExtractionOutcome:
        outcome = ExtractionOutcome()
        by_id = {s.id: s for s in segments}
        plan = plan_targets(items, findings, [a.question_id for a in answers])
        document = render_segments(segments, ranks)
        current = list(items)
        for kind in repair_kinds(plan):
            known = [(i.key, i.type, i.title) for i in current]
            task = repair_task(kind, plan[kind], current, answers, render_context(known))
            batch, usage, repairs = self._call_task(kind, document, task)
            outcome.usage = outcome.usage + usage
            outcome.repairs += repairs
            outcome.calls += 1
            kept, rejected = sanitize(batch, by_id)
            outcome.rejections.extend(rejected)
            current = merge(current, kept)
        outcome.items = current
        return outcome
