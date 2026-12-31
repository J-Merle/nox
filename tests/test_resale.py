from nox.domain.item import Effect, Item
from nox.domain.resale import appraise, deals
from nox.domain.stats import StatId


def item(uid: int, price: int, *effects: tuple[int, int]) -> Item:
    return Item(uid, 1, 1, tuple(Effect(i, v) for i, v in effects), (price, 0, 0, 0))


def test_resale_undercuts_cheapest_comparable_and_pays_tax() -> None:
    cheap = item(1, 10_000, (StatId.VITA, 100))
    better = item(2, 50_001, (StatId.VITA, 105))
    pricier = item(3, 80_000, (StatId.VITA, 120))
    [a, *_] = appraise([cheap, better, pricier])
    assert a.resale == 50_000
    assert a.profit == 49_000 - 10_000
    assert a.comparables == 2


def test_slightly_worse_offer_within_tolerance_is_comparable() -> None:
    target = item(1, 10_000, (StatId.VITA, 100))
    near = item(2, 9_000, (StatId.VITA, 91))
    far = item(3, 8_000, (StatId.VITA, 89))
    expensive = item(4, 90_000, (StatId.VITA, 200))
    [a, *_] = appraise([target, near, far, expensive])
    assert a.resale == 8_999


def test_maluses_do_not_prevent_comparison() -> None:
    target = item(1, 5_000, (StatId.PM, 1), (StatId.AGI_DEBUF, 20))
    worse_malus = item(2, 6_000, (StatId.PM, 1), (StatId.AGI_DEBUF, 50))
    assert appraise([target, worse_malus])[0].resale == 5_999


def test_unique_stat_has_no_estimate() -> None:
    exo = item(1, 10_000, (StatId.VITA, 100), (StatId.PA, 1))
    plain = item(2, 90_000, (StatId.VITA, 200))
    a = appraise([exo, plain])[0]
    assert (a.resale, a.profit, a.comparables) == (None, None, 0)


def test_deals_filters_and_sorts_by_profit() -> None:
    items = [
        item(1, 10_000, (StatId.VITA, 100)),
        item(2, 40_000, (StatId.VITA, 150)),
        item(3, 100_000, (StatId.VITA, 160)),
    ]
    assert [d.item.uid for d in deals(items)] == [2, 1]
    assert [d.item.uid for d in deals(items, min_margin=2.0)] == [1]
    assert [d.item.uid for d in deals(items, min_profit=50_000)] == [2]
