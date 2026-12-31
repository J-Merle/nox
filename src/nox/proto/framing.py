"""Split a reassembled TCP byte stream into messages.

Each message on the wire is ``varint(length) + protobuf payload``. Capture may start in the
middle of a message (or bytes may be lost), so the decoder starts *unsynced* and locks on the
first complete frame that contains an ``Any`` type URL (``type.ankama.com/...``).
"""

from __future__ import annotations

import logging

from nox.proto.envelope import ANY_MARKER, find_any
from nox.proto.wire import DecodeError, iter_fields, read_varint

log = logging.getLogger(__name__)

MAX_FRAME_SIZE = 16 * 1024 * 1024
# Max distance between a frame start and the type URL marker it contains:
# length prefix + a few nested (tag + length) headers.
SYNC_LOOKBACK = 32
# While unsynced, ignore candidate frames claiming more than this, so a bogus length read
# from garbage bytes cannot stall resynchronization for long.
SYNC_MAX_FRAME_SIZE = 1024 * 1024


class FrameDecoder:
    def __init__(self, max_frame_size: int = MAX_FRAME_SIZE) -> None:
        self._buf = bytearray()
        self._synced = False
        self._max_frame_size = max_frame_size

    @property
    def synced(self) -> bool:
        return self._synced

    def reset(self) -> None:
        """Forget buffered bytes, e.g. after a TCP gap."""
        self._buf.clear()
        self._synced = False

    def feed(self, data: bytes) -> list[bytes]:
        """Add stream bytes and return the payloads of every completed frame."""
        self._buf += data
        frames: list[bytes] = []
        while True:
            if not self._synced and not self._sync():
                break
            frame = self._next_frame()
            if frame is None:
                if self._synced:
                    break  # incomplete frame: wait for more data
                continue  # sync lost: resync on the remaining bytes now
            frames.append(frame)
        return frames

    def _next_frame(self) -> bytes | None:
        try:
            length, start = read_varint(self._buf)
        except DecodeError as exc:
            if len(self._buf) >= 10:
                self._lose_sync(f"bad length prefix: {exc}")
            return None
        if length > self._max_frame_size:
            self._lose_sync(f"frame length {length} too large")
            return None
        end = start + length
        if end > len(self._buf):
            return None
        payload = bytes(self._buf[start:end])
        if not _is_valid_message(payload):
            self._lose_sync("frame payload is not valid protobuf")
            return None
        del self._buf[:end]
        return payload

    def _lose_sync(self, reason: str) -> None:
        log.warning("Lost stream sync (%s), resynchronizing", reason)
        self._synced = False
        del self._buf[:1]

    def _sync(self) -> bool:
        """Drop bytes until the buffer starts at a frame boundary. Return True when synced."""
        search_from = 0
        while True:
            marker = self._buf.find(ANY_MARKER, search_from)
            if marker < 0:
                # Keep a tail that may contain a partial marker plus its frame header.
                keep = SYNC_LOOKBACK + len(ANY_MARKER)
                if len(self._buf) > keep:
                    del self._buf[: len(self._buf) - keep]
                return False
            waiting = False
            for start in range(max(0, marker - SYNC_LOOKBACK), marker):
                result = self._check_frame_at(start, marker)
                if result is True:
                    if start:
                        log.debug("Synced after skipping %d bytes", start)
                    del self._buf[:start]
                    self._synced = True
                    return True
                if result is None:
                    waiting = True
            if waiting:
                # A candidate frame is still incomplete: wait for more data.
                return False
            search_from = marker + 1

    def _check_frame_at(self, start: int, marker: int) -> bool | None:
        """True: valid frame. False: not a frame start. None: plausible but incomplete."""
        try:
            length, payload_start = read_varint(self._buf, start)
        except DecodeError:
            return False
        end = payload_start + length
        if length > SYNC_MAX_FRAME_SIZE or payload_start > marker or end <= marker:
            return False
        if end > len(self._buf):
            return None
        # Require a well-formed Any, not only the marker bytes, to avoid false syncs.
        return find_any(bytes(self._buf[payload_start:end])) is not None


def _is_valid_message(payload: bytes) -> bool:
    try:
        for _ in iter_fields(payload):
            pass
    except DecodeError:
        return False
    return True
