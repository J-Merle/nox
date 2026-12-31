"""Offline inputs: pcap/pcapng captures and hex stream dumps."""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

from scapy.utils import PcapReader

from nox.capture.common import segment_from_packet
from nox.net.reassembly import TcpSegment

HEX_SUFFIXES = {".hex", ".txt"}
_NON_HEX = re.compile(r"[^0-9a-fA-F]")


def is_hex_dump(path: Path) -> bool:
    return path.suffix.lower() in HEX_SUFFIXES


def read_pcap(path: Path) -> Iterator[TcpSegment]:
    """Yield TCP segments from a .pcap or .pcapng file."""
    with PcapReader(str(path)) as reader:
        for pkt in reader:
            seg = segment_from_packet(pkt)
            if seg is not None:
                yield seg


def read_hex_dump(path: Path) -> bytes:
    """Read ordered server -> client stream bytes.

    Format: hex digits, any whitespace/separators ignored, ``#`` starts a comment.
    """
    digits = []
    for line in path.read_text(encoding="utf-8").splitlines():
        digits.append(_NON_HEX.sub("", line.split("#", 1)[0]))
    text = "".join(digits)
    if len(text) % 2:
        raise ValueError(f"{path}: odd number of hex digits")
    return bytes.fromhex(text)
