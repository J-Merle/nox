from nox.domain.item import Effect
from nox.domain.stats import StatId
from nox.messages.hdv import HdvListing
from nox.pipeline import Pipeline


def _listing(frame: bytes) -> HdvListing:
    [msg] = Pipeline().feed_stream(frame)
    assert isinstance(msg.parsed, HdvListing)
    return msg.parsed


def test_dora_listing(dora_frame: bytes) -> None:
    listing = _listing(dora_frame)
    assert (listing.gid, listing.type_id, len(listing.items)) == (6481, 16, 16)

    first = listing.items[0]
    assert first.uid == 121526
    assert first.prices == (499999, 0, 0)
    assert first.price == 499999
    assert first.effects[:2] == (Effect(StatId.STRENGTH, 90), Effect(StatId.INTEL, 78))
    assert {i.gid for i in listing.items} == {6481}


def test_gelanos_text_effect(gelanos_frame: bytes) -> None:
    listing = _listing(gelanos_frame)
    assert (listing.gid, listing.type_id, len(listing.items)) == (2469, 9, 29)
    crafted = [i for i in listing.items if any(e.text for e in i.effects)]
    assert crafted[0].uid == 133681
    assert Effect(StatId.CRAFTED_BY, None, "Wazibu") in crafted[0].effects


def test_unknown_type_is_not_parsed(dora_frame: bytes) -> None:
    patched = dora_frame.replace(b"type.ankama.com/iqs", b"type.ankama.com/zzz")
    [msg] = Pipeline().feed_stream(patched)
    assert msg.any is not None and msg.any.type_name == "zzz"
    assert msg.parsed is None and msg.error is None
