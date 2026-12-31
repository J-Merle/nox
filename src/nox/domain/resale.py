"""Resale estimate: is an offer cheap enough to buy and sell again for a profit?

An offer's resale value is 1 kama under the cheapest *other* offer a buyer would accept instead:
one whose stats are all at least as good, within ``TOLERANCE`` (10% worse per stat is still
"as good"). Without the tolerance, a single overpriced but slightly better offer would set the
value even when near-identical offers are much cheaper. Maluses are ignored: random malus rolls
rarely beat each other and matter little to buyers (this can miss deals, not invent them).
Offers with a stat no other offer matches (e.g. exos) get no estimate. Estimates based on a
single comparable offer (``comparables == 1``) are fragile: that offer may never sell.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from nox.domain.item import Item
from nox.domain.stats import DEBUFF_IDS

SALE_TAX_PERCENT = 2
UNDERCUT = 1
TOLERANCE = 0.1

StatKey = tuple[int, int]  # (effect id, 0 = value | 1 = dice min | 2 = dice max)


@dataclass(frozen=True, slots=True)
class Appraisal:
    item: Item
    resale: int | None
    profit: int | None
    margin: float | None  # profit / purchase price
    comparables: int  # other priced offers at least as good


def stat_vector(item: Item) -> Mapping[StatKey, int]:
    """Comparable stats, higher is better; text effects and maluses are ignored."""
    stats: dict[StatKey, int] = {}
    for e in item.effects:
        if e.dice is not None:
            stats[(e.id, 1)] = stats.get((e.id, 1), 0) + e.dice[0]
            stats[(e.id, 2)] = stats.get((e.id, 2), 0) + e.dice[1]
        elif e.value is not None and e.id not in DEBUFF_IDS:
            stats[(e.id, 0)] = stats.get((e.id, 0), 0) + e.value
    return stats


def at_least_as_good(
    a: Mapping[StatKey, int], b: Mapping[StatKey, int], tolerance: float = TOLERANCE
) -> bool:
    """True if every stat of ``a`` is >= the one of ``b``, minus ``tolerance`` of its size."""
    return all(
        a.get(k, 0) >= b.get(k, 0) - abs(b.get(k, 0)) * tolerance for k in a.keys() | b.keys()
    )


def net_of_tax(price: int) -> int:
    return price * (100 - SALE_TAX_PERCENT) // 100


def appraise(items: Iterable[Item]) -> list[Appraisal]:
    priced = [(i, i.price, stat_vector(i)) for i in items]
    result = []
    for n, (item, price, stats) in enumerate(priced):
        competitors = [
            p
            for m, (_, p, other_stats) in enumerate(priced)
            if m != n and p is not None and at_least_as_good(other_stats, stats)
        ]
        if price is None or not competitors:
            result.append(Appraisal(item, None, None, None, len(competitors)))
            continue
        resale = min(competitors) - UNDERCUT
        profit = net_of_tax(resale) - price
        result.append(Appraisal(item, resale, profit, profit / price, len(competitors)))
    return result


def deals(items: Iterable[Item], min_profit: int = 1, min_margin: float = 0.0) -> list[Appraisal]:
    """Profitable offers, best profit first."""
    found = [
        a
        for a in appraise(items)
        if a.profit is not None
        and a.margin is not None
        and a.profit >= min_profit
        and a.margin >= min_margin
    ]
    return sorted(found, key=lambda a: a.profit or 0, reverse=True)
