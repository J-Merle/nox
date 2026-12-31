from nox.domain.item import Effect, Item
from nox.domain.scoring import power, rank, score
from nox.domain.stats import StatId


def item(uid: int, price: int, *effects: tuple[int, int]) -> Item:
    return Item(uid, 1, 1, tuple(Effect(i, v) for i, v in effects), (price, 0, 0))


def test_power_uses_weights_and_ignores_unweighted_stats() -> None:
    it = item(1, 1000, (StatId.PA, 1), (StatId.VITA, 50), (StatId.WISDOM, 30))
    assert power(it) == 150


def test_negative_stats_reduce_power() -> None:
    assert power(item(1, 1000, (StatId.VITA, 50), (StatId.STRENGTH, -20))) == 30


def test_item_without_unit_price_has_no_efficiency() -> None:
    assert score(item(1, 0, (StatId.VITA, 50))).efficiency is None


def test_rank_best_efficiency_first_unpriced_last() -> None:
    items = [
        item(1, 0, (StatId.VITA, 500)),
        item(2, 1000, (StatId.VITA, 10)),
        item(3, 1000, (StatId.VITA, 50)),
    ]
    assert [s.item.uid for s in rank(items)] == [3, 2, 1]
