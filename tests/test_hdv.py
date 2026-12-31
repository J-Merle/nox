from pathlib import Path

from nox.capture.replay import read_hex_dump
from nox.domain.item import Effect
from nox.domain.scoring import power
from nox.domain.stats import StatId
from nox.messages.hdv import HdvListing
from nox.pipeline import Pipeline

FIXTURES = Path(__file__).parent / "fixtures"


def load_frame(name: str) -> bytes:
    return read_hex_dump(FIXTURES / f"{name}.hex")


def _listing(frame: bytes) -> HdvListing:
    [msg] = Pipeline().feed_stream(frame)
    assert isinstance(msg.parsed, HdvListing)
    return msg.parsed


def test_dora_listing(dora_frame: bytes) -> None:
    listing = _listing(dora_frame)
    assert (listing.gid, listing.type_id, len(listing.items)) == (703, 16, 30)

    first = listing.items[0]
    assert first.uid == 238804
    assert first.prices == (17999, 0, 0, 0)
    assert first.price == 17999
    assert first.effects[:2] == (Effect(StatId.STRENGTH, 42), Effect(StatId.INTEL, 41))
    assert {i.gid for i in listing.items} == {703}


def test_gelano_text_effect(gelano_frame: bytes) -> None:
    listing = _listing(gelano_frame)
    assert (listing.gid, listing.type_id, len(listing.items)) == (2469, 9, 164)
    crafted = [i for i in listing.items if any(e.text for e in i.effects)]
    assert crafted[0].uid == 471841
    assert Effect(StatId.CRAFTED_BY, None, "Falwar") in crafted[0].effects


def test_maluses_are_debuff_ids_with_positive_values() -> None:
    boots = _listing(load_frame("hdv_bottes_satisfaction")).items[0]
    assert boots.uid == 12473
    assert boots.effects == (
        Effect(StatId.PM, 1),
        Effect(StatId.AGI_DEBUF, 26),
        Effect(StatId.STRENGTH_DEBUF, 35),
        Effect(StatId.LUCK_DEBUF, 37),
        Effect(StatId.INTEL_DEBUF, 41),
    )
    assert power(boots) == 100 - 139


def test_weapon_damage_lines_have_dice() -> None:
    weapon = _listing(load_frame("hdv_weapon")).items[0]
    assert (weapon.gid, weapon.type_id) == (2440, 6)
    assert Effect(StatId.WEAPON_EARTH, dice=(4, 8)) in weapon.effects
    assert Effect(StatId.POWER, 25) in weapon.effects


def test_listing_without_offers_keeps_gid() -> None:
    listing = _listing(load_frame("hdv_empty"))
    assert (listing.gid, listing.type_id, listing.items) == (2469, 9, ())


def test_unknown_type_is_not_parsed(dora_frame: bytes) -> None:
    patched = dora_frame.replace(b"type.ankama.com/csrv", b"type.ankama.com/zzzz")
    [msg] = Pipeline().feed_stream(patched)
    assert msg.any is not None and msg.any.type_name == "zzzz"
    assert msg.parsed is None and msg.error is None
