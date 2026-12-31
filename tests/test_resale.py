from nox.domain.item import Effect, Item
from nox.domain.resale import appraise, deals
from nox.domain.stats import StatId


def item(uid: int, price: int, vita: int) -> Item:
    return Item(uid, 1, 1, (Effect(StatId.VITA, vita),), (price, 0, 0, 0))


def test_resale_is_power_times_median_ratio_of_similar_offers() -> None:
    target = item(1, 10_000, 100)
    similar = [item(2, 50_000, 100), item(3, 60_000, 100), item(4, 9_000_000, 100)]
    far = item(5, 1_000, 200)
    [a, *_] = appraise([target, *similar, far])
    assert a.comparables == 3
    assert a.resale == 60_000
    assert a.profit == 58_800 - 10_000


def test_offer_without_similar_power_has_no_estimate() -> None:
    a = appraise([item(1, 10_000, 100), item(2, 50_000, 121)])[0]
    assert (a.resale, a.profit, a.comparables) == (None, None, 0)


def test_deals_filters_and_sorts_by_profit() -> None:
    items = [item(1, 10_000, 100), item(2, 40_000, 100), item(3, 100_000, 100)]
    assert [d.item.uid for d in deals(items)] == [1, 2]
    assert [d.item.uid for d in deals(items, min_margin=2.0)] == [1]
    assert [d.item.uid for d in deals(items, min_profit=40_000)] == [1]
