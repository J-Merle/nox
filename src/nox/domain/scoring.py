"""Item power and efficiency (power per kama)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from nox.domain.item import Item
from nox.domain.stats import StatId

DEFAULT_WEIGHTS: Mapping[int, float] = {
    StatId.PA: 100,
    StatId.PM: 100,
    StatId.INIT: 0.1,
    StatId.VITA: 1,
    StatId.INTEL: 1,
    StatId.STRENGTH: 1,
    StatId.LUCK: 1,
    StatId.AGILITY: 1,
    StatId.DAMAGE_EARTH: 5,
    StatId.DAMAGE_FIRE: 5,
    StatId.DAMAGE_WATER: 5,
    StatId.DAMAGE_AIR: 5,
    StatId.DAMAGE_NEUTRAL: 5,
    StatId.INTEL_DEBUF: -1,
    StatId.STRENGTH_DEBUF: -1,
    StatId.LUCK_DEBUF: -1,
    StatId.AGI_DEBUF: -1,
}


@dataclass(frozen=True, slots=True)
class ScoredItem:
    item: Item
    power: float
    efficiency: float | None


def power(item: Item, weights: Mapping[int, float] = DEFAULT_WEIGHTS) -> float:
    return sum(weights.get(e.id, 0) * e.value for e in item.effects if e.value is not None)


def score(item: Item, weights: Mapping[int, float] = DEFAULT_WEIGHTS) -> ScoredItem:
    p = power(item, weights)
    price = item.price
    return ScoredItem(item, p, p / price if price else None)


def rank(items: Iterable[Item], weights: Mapping[int, float] = DEFAULT_WEIGHTS) -> list[ScoredItem]:
    """Best efficiency first; items without a unit price go last."""
    scored = [score(i, weights) for i in items]
    return sorted(
        scored,
        key=lambda s: (s.efficiency is not None, s.efficiency or 0.0),
        reverse=True,
    )
