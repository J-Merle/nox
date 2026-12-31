from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Effect:
    id: int
    value: int | None = None
    text: str | None = None
    # Weapon damage line: (min, max).
    dice: tuple[int, int] | None = None


@dataclass(frozen=True, slots=True)
class Item:
    uid: int
    gid: int
    type_id: int | None
    effects: tuple[Effect, ...]
    # Prices for lots of 1, 10, 100 and 1000 (0 = not sold in that lot size).
    prices: tuple[int, ...]

    @property
    def price(self) -> int | None:
        """Price of a single unit, or None when not sold by 1."""
        return self.prices[0] if self.prices and self.prices[0] > 0 else None
