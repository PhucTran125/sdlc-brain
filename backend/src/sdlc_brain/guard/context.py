from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from ..core.models import AcceptanceCriterion, Feature, Item, Question, Rule, TestCase
from ..core.segment import Segment
from .findings import Finding


@dataclass
class KbContext:
    items: list[Item]
    segments: dict[str, Segment]
    existing_ids: set[str] = field(default_factory=set)
    ranks: dict[str, int] = field(default_factory=dict)

    def of_type[T: Item](self, cls: type[T]) -> list[T]:
        return [i for i in self.items if isinstance(i, cls)]

    @property
    def features(self) -> list[Feature]:
        return self.of_type(Feature)

    @property
    def rules(self) -> list[Rule]:
        return self.of_type(Rule)

    @property
    def tests(self) -> list[TestCase]:
        return self.of_type(TestCase)

    @property
    def questions(self) -> list[Question]:
        return self.of_type(Question)

    def acceptance(self) -> Iterable[tuple[Feature, AcceptanceCriterion]]:
        for feat in self.features:
            for ac in feat.acceptance:
                yield feat, ac

    def known_ids(self) -> set[str]:
        ids = {i.id for i in self.items if i.id}
        ids |= {ac.id for _, ac in self.acceptance() if ac.id}
        return ids | self.existing_ids

    def feature_of(self, item: Item) -> str | None:
        if isinstance(item, Feature):
            return item.id
        if isinstance(item, TestCase):
            owners = {f.id for f, ac in self.acceptance() if ac.id in item.covers}
            return next(iter(owners), None)
        return None


def finding(criterion: str, message: str, **kw: object) -> Finding:
    return Finding(criterion=criterion, severity="blocker", message=message, **kw)
