"""Plain-text rendering for the CLI (kept out of the core so a GUI can replace it)."""

from __future__ import annotations

from collections.abc import Mapping

from nox.domain.item import Effect
from nox.domain.scoring import DEFAULT_WEIGHTS, rank
from nox.domain.stats import stat_label
from nox.messages.hdv import HdvListing
from nox.pipeline import DecodedMessage
from nox.proto.wire import DecodeError, format_message


def format_effect(effect: Effect) -> str:
    label = stat_label(effect.id)
    if effect.text is not None:
        return f"{label} {effect.text!r}"
    if effect.dice is not None:
        return f"{label} {effect.dice[0]}-{effect.dice[1]}"
    return f"{label} {effect.value}"


def format_listing(
    listing: HdvListing, top: int = 5, weights: Mapping[int, float] = DEFAULT_WEIGHTS
) -> str:
    ranked = rank(listing.items, weights)
    shown = ranked[:top] if top > 0 else ranked
    lines = [
        f"HDV item gid={listing.gid} type={listing.type_id}: {len(listing.items)} offers"
        f" (top {len(shown)} by efficiency)",
        f"  {'#':>2}  {'uid':>8}  {'price':>11}  {'power':>7}  {'power/1k':>9}  effects",
    ]
    for i, s in enumerate(shown, 1):
        price = f"{s.item.price:,}" if s.item.price else "-"
        eff = f"{s.efficiency * 1000:.3f}" if s.efficiency is not None else "-"
        effects = ", ".join(format_effect(e) for e in s.item.effects)
        lines.append(f"  {i:>2}  {s.item.uid:>8}  {price:>11}  {s.power:>7g}  {eff:>9}  {effects}")
    return "\n".join(lines)


def format_debug(msg: DecodedMessage) -> str:
    type_url = msg.any.type_url if msg.any else "<no Any found>"
    path = ".".join(map(str, msg.any.path)) if msg.any else "-"
    header = f"--- {msg.flow} | {type_url} | path {path} | {len(msg.frame)} bytes"
    if msg.error:
        header += f" | parse error: {msg.error}"
    body_bytes = msg.any.value if msg.any else msg.frame
    try:
        body = format_message(body_bytes)
    except DecodeError as exc:
        body = f"(undecodable: {exc}) 0x{body_bytes.hex()}"
    return f"{header}\n{body}"
