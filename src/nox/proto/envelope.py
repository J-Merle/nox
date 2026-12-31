"""Locate the ``google.protobuf.Any`` (type URL + value) inside a frame."""

from __future__ import annotations

from dataclasses import dataclass

from nox.proto.wire import DecodeError, Message, WireType

ANY_MARKER = b"type.ankama.com/"
MAX_ENVELOPE_DEPTH = 4


@dataclass(frozen=True, slots=True)
class AnyMessage:
    type_url: str
    value: bytes
    # Field numbers leading from the frame root to the Any (observed: (3, 1)).
    path: tuple[int, ...] = ()

    @property
    def type_name(self) -> str:
        """Short message type, e.g. ``"csrv"`` for ``type.ankama.com/csrv``."""
        return self.type_url.rsplit("/", 1)[-1]


def find_any(frame: bytes) -> AnyMessage | None:
    """Return the first Any found depth-first, or None."""
    try:
        return _find(Message.parse(frame), (), 0)
    except DecodeError:
        return None


def _find(msg: Message, path: tuple[int, ...], depth: int) -> AnyMessage | None:
    type_url = msg.get(1)
    value = msg.get(2)
    if (
        type_url is not None
        and isinstance(type_url.value, bytes)
        and type_url.value.startswith(ANY_MARKER)
    ):
        raw_value = value.value if value is not None and isinstance(value.value, bytes) else b""
        try:
            url = type_url.value.decode("utf-8")
        except UnicodeDecodeError:
            return None
        return AnyMessage(url, raw_value, path)

    if depth >= MAX_ENVELOPE_DEPTH:
        return None
    for f in msg.fields:
        if f.wire_type is not WireType.LEN or not isinstance(f.value, bytes):
            continue
        if ANY_MARKER not in f.value:
            continue
        try:
            sub = Message.parse(f.value)
        except DecodeError:
            continue
        found = _find(sub, (*path, f.number), depth + 1)
        if found is not None:
            return found
    return None
