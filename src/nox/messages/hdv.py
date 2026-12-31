"""HDV (auction house) item listing: ``type.ankama.com/iqs``.

Field map (see docs/protocol.md):
    iqs { 1: item gid, 2: item type id, 3: repeated entry }
    entry { 1: uid, 2: gid, 3: type id, 4: repeated effect, 5: packed prices [x1, x10, x100] }
    effect { 1: effect id, 2: text (optional), 3: value }
"""

from __future__ import annotations

from dataclasses import dataclass

from nox.domain.item import Effect, Item
from nox.messages.registry import registry
from nox.proto.wire import DecodeError, Message, to_int32

TYPE_NAME = "iqs"


@dataclass(frozen=True, slots=True)
class HdvListing:
    gid: int
    type_id: int | None
    items: tuple[Item, ...]


@registry.register(TYPE_NAME)
def parse_hdv_listing(value: bytes) -> HdvListing:
    msg = Message.parse(value)
    gid = msg.varint(1)
    if gid is None:
        raise DecodeError("iqs without item gid")
    return HdvListing(
        gid=gid,
        type_id=msg.varint(2),
        items=tuple(_parse_entry(e) for e in msg.messages(3)),
    )


def _parse_entry(entry: Message) -> Item:
    return Item(
        uid=entry.varint(1, 0) or 0,
        gid=entry.varint(2, 0) or 0,
        type_id=entry.varint(3),
        effects=tuple(_parse_effect(e) for e in entry.messages(4)),
        prices=tuple(entry.packed_varints(5)),
    )


def _parse_effect(effect: Message) -> Effect:
    effect_id = effect.varint(1)
    if effect_id is None:
        raise DecodeError("effect without id")
    value = effect.varint(3)
    return Effect(
        id=effect_id,
        value=None if value is None else to_int32(value),
        text=effect.string(2),
    )
