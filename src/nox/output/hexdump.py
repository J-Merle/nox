"""Save decoded frames as ``.hex`` files usable as test fixtures (``nox replay x.hex``)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from nox.pipeline import DecodedMessage
from nox.proto.wire import encode_varint

BYTES_PER_LINE = 32


def format_hex_frame(msg: DecodedMessage) -> str:
    frame = encode_varint(len(msg.frame)) + msg.frame
    type_url = msg.any.type_url if msg.any else "<no Any found>"
    lines = [
        f"# {type_url} ({len(frame)} bytes), flow {msg.flow}",
        f"# Saved {datetime.now().isoformat(timespec='seconds')} by nox --save-hex.",
        "# TODO: game version, in-game action, values seen on screen. Remove personal data.",
        "# Server -> client stream bytes, hex, '#' starts a comment.",
    ]
    for i in range(0, len(frame), BYTES_PER_LINE):
        lines.append(frame[i : i + BYTES_PER_LINE].hex(" "))
    return "\n".join(lines) + "\n"


class HexSaver:
    """Write each message to ``<dir>/<counter>_<type>.hex``."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self._count = 0

    def save(self, msg: DecodedMessage) -> Path:
        self.directory.mkdir(parents=True, exist_ok=True)
        self._count += 1
        type_name = msg.any.type_name if msg.any else "unknown"
        path = self.directory / f"{self._count:04d}_{type_name}.hex"
        path.write_text(format_hex_frame(msg), encoding="utf-8")
        return path
