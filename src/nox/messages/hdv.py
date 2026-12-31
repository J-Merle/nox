"""HDV (auction house) item listing: ``type.ankama.com/csrv``.

Field map (see docs/protocol.md, game version of 2026-12-31):
    csrv { 1: item type id, 2: repeated offer, 3: item gid (only when there is no offer) }
    offer { 1: uid, 2: packed prices [x1, x10, x100, x1000], 3: type id,
            4: repeated effect, 5: gid }
    effect { 8: effect id, 2: value, 7: text (optional), 1: dice {1: min, 2: max} (weapons) }
"""

from __future__ import annotations

from dataclasses import dataclass

from nox.domain.item import Effect, Item
from nox.messages.registry import registry
from nox.proto.wire import DecodeError, Message, to_int32

TYPE_NAME = "csrv"


@dataclass(frozen=True, slots=True)
class HdvListing:
    gid: int | None
    type_id: int | None
    items: tuple[Item, ...]


@registry.register(TYPE_NAME)
def parse_hdv_listing(value: bytes) -> HdvListing:
    msg = Message.parse(value)
    items = tuple(_parse_offer(o) for o in msg.messages(2))
    gid = msg.varint(3)
    if gid is None and items:
        gid = items[0].gid
    return HdvListing(gid=gid, type_id=msg.varint(1), items=items)


def _parse_offer(offer: Message) -> Item:
    return Item(
        uid=offer.varint(1, 0) or 0,
        gid=offer.varint(5, 0) or 0,
        type_id=offer.varint(3),
        effects=tuple(_parse_effect(e) for e in offer.messages(4)),
        prices=tuple(offer.packed_varints(2)),
    )


def _parse_effect(effect: Message) -> Effect:
    effect_id = effect.varint(8)
    if effect_id is None:
        raise DecodeError("effect without id")
    value = effect.varint(2)
    dice = effect.message(1)
    return Effect(
        id=effect_id,
        value=None if value is None else to_int32(value),
        text=effect.string(7),
        dice=None if dice is None else (dice.varint(1, 0) or 0, dice.varint(2, 0) or 0),
    )
