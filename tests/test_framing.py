from nox.proto.envelope import find_any
from nox.proto.framing import FrameDecoder
from nox.proto.wire import read_varint


def _payload(frame: bytes) -> bytes:
    _, start = read_varint(frame)
    return frame[start:]


def test_frame_split_at_every_byte(dora_frame: bytes) -> None:
    for cut in range(1, len(dora_frame)):
        decoder = FrameDecoder()
        frames = decoder.feed(dora_frame[:cut]) + decoder.feed(dora_frame[cut:])
        assert frames == [_payload(dora_frame)], cut


def test_consecutive_frames(dora_frame: bytes, gelanos_frame: bytes) -> None:
    frames = FrameDecoder().feed(dora_frame + gelanos_frame + dora_frame)
    assert [len(f) for f in frames] == [1001, 989, 1001]


def test_resync_after_mid_stream_start(dora_frame: bytes, gelanos_frame: bytes) -> None:
    # Capture starting inside a previous frame, with a decoy marker in the garbage.
    garbage = b"\x07garbage-tail-of-previous-frame type.ankama.com/xx"
    frames = FrameDecoder().feed(garbage + dora_frame + gelanos_frame)
    assert frames == [_payload(dora_frame), _payload(gelanos_frame)]


def test_reset_drops_partial_frame(dora_frame: bytes, gelanos_frame: bytes) -> None:
    decoder = FrameDecoder()
    assert decoder.feed(dora_frame[:500]) == []
    decoder.reset()
    assert decoder.feed(gelanos_frame) == [_payload(gelanos_frame)]


def test_find_any_in_envelope(dora_frame: bytes) -> None:
    any_msg = find_any(_payload(dora_frame))
    assert any_msg is not None
    assert any_msg.type_name == "iqs"
    assert any_msg.path == (3, 1)


def test_resync_within_one_feed_after_corrupt_frame(
    dora_frame: bytes, gelanos_frame: bytes
) -> None:
    corrupt = b"\x03\xff\xff\xff"
    frames = FrameDecoder().feed(dora_frame + corrupt + gelanos_frame + dora_frame)
    assert frames == [_payload(dora_frame), _payload(gelanos_frame), _payload(dora_frame)]
