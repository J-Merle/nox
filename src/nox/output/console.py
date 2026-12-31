"""Plain-text rendering for the CLI (kept out of the core so a GUI can replace it)."""

from __future__ import annotations

from collections.abc import Mapping

from nox.domain.item import Effect
from nox.domain.resale import SALE_TAX_PERCENT, deals
from nox.domain.scoring import DEFAULT_WEIGHTS, power, rank
from nox.domain.stats import DEBUFF_IDS, stat_label
from nox.messages.hdv import HdvListing
from nox.pipeline import DecodedMessage
from nox.proto.wire import DecodeError, format_message

BOLD, DIM, RED, GREEN, YELLOW, MAGENTA, CYAN = "1", "2", "31", "32", "33", "35", "36"


class Style:
    """Wrap text in ANSI colour codes, or return it unchanged when disabled."""

    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def __call__(self, text: str, *codes: str) -> str:
        codes = tuple(c for c in codes if c)
        if not self.enabled or not codes:
            return text
        return f"\033[{';'.join(codes)}m{text}\033[0m"


PLAIN = Style(False)


def format_effect(effect: Effect, style: Style = PLAIN) -> str:
    label = stat_label(effect.id)
    if effect.text is not None:
        return style(f"{label} {effect.text!r}", DIM)
    if effect.dice is not None:
        return f"{label} {effect.dice[0]}-{effect.dice[1]}"
    if effect.id in DEBUFF_IDS:
        return style(f"{label} {effect.value}", RED)
    return f"{label} {effect.value}"


def _effects(effects: tuple[Effect, ...], style: Style) -> str:
    return ", ".join(format_effect(e, style) for e in effects)


def _kamas(value: int | None) -> str:
    return f"{value:,}" if value else "-"


def format_listing(
    listing: HdvListing,
    top: int = 5,
    weights: Mapping[int, float] = DEFAULT_WEIGHTS,
    style: Style = PLAIN,
    min_profit: int = 1,
    min_margin: float = 0.0,
) -> str:
    ranked = rank(listing.items, weights)
    shown = ranked[:top] if top > 0 else ranked
    lines = [
        style(
            f"HDV item gid={listing.gid} type={listing.type_id}: {len(listing.items)} offers",
            BOLD,
            CYAN,
        ),
        style(f"  Best efficiency (top {len(shown)})", BOLD),
        style(
            f"  {'#':>2}  {'uid':>8}  {'price':>11}  {'power':>7}  {'power/1k':>9}  effects", DIM
        ),
    ]
    for i, s in enumerate(shown, 1):
        eff = f"{s.efficiency * 1000:.3f}" if s.efficiency is not None else "-"
        lines.append(
            f"  {i:>2}  {s.item.uid:>8}  {style(f'{_kamas(s.item.price):>11}', YELLOW)}"
            f"  {s.power:>7g}  {style(f'{eff:>9}', GREEN if i == 1 else '')}"
            f"  {_effects(s.item.effects, style)}"
        )

    found = deals(listing.items, min_profit, min_margin, weights)
    shown_deals = found[:top] if top > 0 else found
    rule = (
        f"profit >= {min_profit:,}, margin >= {min_margin:.0%}, {SALE_TAX_PERCENT}% tax included,"
        " comp = similar offers compared"
    )
    if not found:
        lines.append(style(f"  No resale deal ({rule})", DIM))
        return "\n".join(lines)
    lines += [
        style(f"  Resale deals: {len(found)} ({rule})", BOLD, MAGENTA),
        style(
            f"  {'#':>2}  {'uid':>8}  {'price':>11}  {'power':>7}  {'power/1k':>9}"
            f"  {'resale':>11}  {'profit':>11}"
            f"  {'margin':>7}  {'comp':>4}  effects",
            DIM,
        ),
    ]
    for i, d in enumerate(shown_deals, 1):
        margin = d.margin or 0.0
        # A median over a single similar offer is fragile: show it as risky.
        color = GREEN if d.comparables > 1 else YELLOW
        p = power(d.item, weights)
        eff = f"{p / d.item.price * 1000:.3f}" if d.item.price else "-"
        lines.append(
            f"  {i:>2}  {d.item.uid:>8}  {style(f'{_kamas(d.item.price):>11}', YELLOW)}"
            f"  {p:>7g}  {eff:>9}"
            f"  {_kamas(d.resale):>11}  {style(f'{_kamas(d.profit):>11}', BOLD, color)}"
            f"  {style(f'{margin:>7.0%}', color)}  {style(f'{d.comparables:>4}', color)}"
            f"  {_effects(d.item.effects, style)}"
        )
    return "\n".join(lines)


def format_debug(msg: DecodedMessage, style: Style = PLAIN) -> str:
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
    return f"{style(header, DIM, MAGENTA if msg.error is None else RED)}\n{body}"
