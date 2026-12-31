"""Resale estimate: is an offer cheap enough to buy and sell again for a profit?

An offer's estimated value is its power times the median kama/power ratio of similar offers:
the other priced offers of the listing whose power is within ``SIMILAR_POWER`` (20%) of its own.
Profit is that value minus the 2% sale tax minus the purchase price. Offers without positive
power, or without similar offers, get no estimate. The median (not the mean) keeps a few
overpriced listings from inflating the estimate.
"""

from __future__ import annotations

import statistics
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from nox.domain.item import Item
from nox.domain.scoring import DEFAULT_WEIGHTS, power

SALE_TAX_PERCENT = 2
SIMILAR_POWER = 0.2


@dataclass(frozen=True, slots=True)
class Appraisal:
    item: Item
    resale: int | None
    profit: int | None
    margin: float | None  # profit / purchase price
    comparables: int  # similar offers used for the median


def net_of_tax(price: int) -> int:
    return price * (100 - SALE_TAX_PERCENT) // 100


def appraise(
    items: Iterable[Item], weights: Mapping[int, float] = DEFAULT_WEIGHTS
) -> list[Appraisal]:
    scored = [(i, i.price, power(i, weights)) for i in items]
    result = []
    for n, (item, price, p) in enumerate(scored):
        ratios = [
            other_price / other_p
            for m, (_, other_price, other_p) in enumerate(scored)
            if m != n
            and other_price is not None
            and p > 0
            and abs(other_p - p) <= p * SIMILAR_POWER
        ]
        if price is None or not ratios:
            result.append(Appraisal(item, None, None, None, len(ratios)))
            continue
        resale = round(p * statistics.median(ratios))
        profit = net_of_tax(resale) - price
        result.append(Appraisal(item, resale, profit, profit / price, len(ratios)))
    return result


def deals(
    items: Iterable[Item],
    min_profit: int = 1,
    min_margin: float = 0.0,
    weights: Mapping[int, float] = DEFAULT_WEIGHTS,
) -> list[Appraisal]:
    """Profitable offers, best profit first."""
    found = [
        a
        for a in appraise(items, weights)
        if a.profit is not None
        and a.margin is not None
        and a.profit >= min_profit
        and a.margin >= min_margin
    ]
    return sorted(found, key=lambda a: a.profit or 0, reverse=True)
