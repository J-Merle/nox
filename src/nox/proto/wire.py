"""Generic Protocol Buffers wire-format decoder (no .proto schema needed)."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from enum import IntEnum

MAX_VARINT_BYTES = 10


class DecodeError(ValueError):
    """Raised when bytes are not valid protobuf wire data."""


class WireType(IntEnum):
    VARINT = 0
    I64 = 1
    LEN = 2
    SGROUP = 3
    EGROUP = 4
    I32 = 5


@dataclass(frozen=True, slots=True)
class Field:
    number: int
    wire_type: WireType
    value: int | bytes


def read_varint(buf: bytes | bytearray, pos: int = 0) -> tuple[int, int]:
    """Return ``(value, new_pos)``. Raises DecodeError if truncated or too long."""
    result = 0
    shift = 0
    for i in range(MAX_VARINT_BYTES):
        if pos + i >= len(buf):
            raise DecodeError("truncated varint")
        byte = buf[pos + i]
        result |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return result, pos + i + 1
        shift += 7
    raise DecodeError("varint longer than 10 bytes")


def encode_varint(value: int) -> bytes:
    if value < 0:
        raise ValueError("cannot encode a negative varint")
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def to_int32(value: int) -> int:
    """Decode a protobuf int32/int64 varint (negatives are 64-bit two's complement)."""
    value &= (1 << 64) - 1
    return value - (1 << 64) if value >= 1 << 63 else value


def zigzag_decode(value: int) -> int:
    """Decode a protobuf sint32/sint64 value."""
    return (value >> 1) ^ -(value & 1)


def iter_fields(buf: bytes) -> Iterator[Field]:
    pos = 0
    end = len(buf)
    while pos < end:
        key, pos = read_varint(buf, pos)
        number = key >> 3
        if number == 0:
            raise DecodeError("field number 0")
        try:
            wire_type = WireType(key & 0x7)
        except ValueError as exc:
            raise DecodeError(f"invalid wire type {key & 0x7}") from exc

        value: int | bytes
        if wire_type is WireType.VARINT:
            value, pos = read_varint(buf, pos)
        elif wire_type is WireType.I64:
            if pos + 8 > end:
                raise DecodeError("truncated fixed64")
            value = int.from_bytes(buf[pos : pos + 8], "little")
            pos += 8
        elif wire_type is WireType.I32:
            if pos + 4 > end:
                raise DecodeError("truncated fixed32")
            value = int.from_bytes(buf[pos : pos + 4], "little")
            pos += 4
        elif wire_type is WireType.LEN:
            length, pos = read_varint(buf, pos)
            if pos + length > end:
                raise DecodeError(f"length {length} overflows buffer")
            value = bytes(buf[pos : pos + length])
            pos += length
        else:
            raise DecodeError("groups are not supported")
        yield Field(number, wire_type, value)


class Message:
    """Decoded message giving typed access to fields by number."""

    __slots__ = ("fields",)

    def __init__(self, fields: list[Field]) -> None:
        self.fields = fields

    @classmethod
    def parse(cls, buf: bytes) -> Message:
        return cls(list(iter_fields(buf)))

    def get_all(self, number: int) -> list[Field]:
        return [f for f in self.fields if f.number == number]

    def get(self, number: int) -> Field | None:
        """Last occurrence wins, like protobuf for singular fields."""
        for f in reversed(self.fields):
            if f.number == number:
                return f
        return None

    def varint(self, number: int, default: int | None = None) -> int | None:
        f = self.get(number)
        if f is None:
            return default
        if f.wire_type is not WireType.VARINT or not isinstance(f.value, int):
            raise DecodeError(f"field {number} is not a varint")
        return f.value

    def bytes_(self, number: int) -> bytes | None:
        f = self.get(number)
        if f is None:
            return None
        if not isinstance(f.value, bytes):
            raise DecodeError(f"field {number} is not length-delimited")
        return f.value

    def string(self, number: int) -> str | None:
        raw = self.bytes_(number)
        if raw is None:
            return None
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise DecodeError(f"field {number} is not valid UTF-8") from exc

    def message(self, number: int) -> Message | None:
        raw = self.bytes_(number)
        return None if raw is None else Message.parse(raw)

    def messages(self, number: int) -> list[Message]:
        result = []
        for f in self.get_all(number):
            if not isinstance(f.value, bytes):
                raise DecodeError(f"field {number} is not length-delimited")
            result.append(Message.parse(f.value))
        return result

    def packed_varints(self, number: int) -> list[int]:
        """Repeated varint field, accepting both packed and unpacked encodings."""
        values: list[int] = []
        for f in self.get_all(number):
            if isinstance(f.value, int):
                values.append(f.value)
                continue
            pos = 0
            while pos < len(f.value):
                v, pos = read_varint(f.value, pos)
                values.append(v)
        return values


def format_message(buf: bytes, indent: int = 0, max_depth: int = 8) -> str:
    """Human-readable tree of an unknown message, for reverse engineering.

    Length-delimited fields are shown as nested messages when they parse as such,
    otherwise as text when printable, otherwise as hex. This is a heuristic.
    """
    lines: list[str] = []
    pad = "  " * indent
    for f in iter_fields(buf):
        head = f"{pad}{f.number} [{f.wire_type.name}]"
        if isinstance(f.value, int):
            lines.append(f"{head} = {f.value}")
            continue
        nested = _try_nested(f.value) if indent < max_depth else None
        if nested is not None:
            lines.append(f"{head} ({len(f.value)} bytes) {{")
            lines.append(format_message(f.value, indent + 1, max_depth))
            lines.append(f"{pad}}}")
        elif _is_printable(f.value):
            lines.append(f"{head} = {f.value.decode('utf-8')!r}")
        else:
            lines.append(f"{head} = 0x{f.value.hex()}")
    return "\n".join(line for line in lines if line)


def _try_nested(raw: bytes) -> list[Field] | None:
    if not raw or _is_printable(raw):
        return None
    try:
        return list(iter_fields(raw))
    except DecodeError:
        return None


def _is_printable(raw: bytes) -> bool:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return text.isprintable()
