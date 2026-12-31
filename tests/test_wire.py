import pytest

from nox.proto.wire import DecodeError, Message, format_message, read_varint, to_int32


def test_read_multibyte_varint() -> None:
    assert read_varint(b"\xe9\x07") == (1001, 2)


@pytest.mark.parametrize("raw", [b"\x80", b"\xff" * 11])
def test_invalid_varint_raises(raw: bytes) -> None:
    with pytest.raises(DecodeError):
        read_varint(raw)


def test_negative_int32_is_sign_extended() -> None:
    value, _ = read_varint(b"\xff" * 9 + b"\x01")
    assert to_int32(value) == -1


def test_truncated_length_delimited_raises() -> None:
    with pytest.raises(DecodeError):
        Message.parse(b"\x0a\x05abc")


def test_packed_and_unpacked_repeated_varints() -> None:
    packed = Message.parse(b"\x2a\x05\x9f\xc2\x1e\x00\x00")
    unpacked = Message.parse(b"\x28\x01\x28\x02")
    assert packed.packed_varints(5) == [499999, 0, 0]
    assert unpacked.packed_varints(5) == [1, 2]


def test_typed_accessors_reject_wrong_wire_type() -> None:
    msg = Message.parse(b"\x0a\x01x")
    with pytest.raises(DecodeError):
        msg.varint(1)


def test_format_message_shows_nested_and_text() -> None:
    out = format_message(b"\x0a\x04\x08\x7d\x18\x05\x12\x02hi")
    assert "1 [VARINT] = 125" in out
    assert "2 [LEN] = 'hi'" in out
