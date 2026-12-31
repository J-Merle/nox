"""Live capture (needs Npcap on Windows, root or CAP_NET_RAW on Linux)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from scapy.interfaces import get_working_ifaces
from scapy.sendrecv import sniff
from scapy.utils import PcapWriter

from nox.capture.common import segment_from_packet
from nox.net.reassembly import TcpSegment


@dataclass(frozen=True, slots=True)
class Interface:
    name: str
    description: str
    ip: str


def list_interfaces() -> list[Interface]:
    return [
        Interface(str(i.name), str(i.description or ""), str(i.ip or ""))
        for i in get_working_ifaces()
    ]


def capture_live(
    on_segment: Callable[[TcpSegment], None],
    *,
    bpf: str,
    iface: str | None = None,
    timeout: float | None = None,
) -> None:
    """Blocking capture; returns on timeout or Ctrl+C."""

    def handle(pkt: Any) -> None:
        seg = segment_from_packet(pkt)
        if seg is not None:
            on_segment(seg)

    sniff(iface=iface, filter=bpf, prn=handle, store=False, timeout=timeout)


def record(
    path: Path,
    *,
    bpf: str,
    iface: str | None = None,
    count: int = 0,
    timeout: float | None = None,
) -> int:
    """Write raw packets (both directions) to a .pcap file. Returns the packet count."""
    written = 0
    writer = PcapWriter(str(path), sync=True)

    def handle(pkt: Any) -> None:
        nonlocal written
        writer.write(pkt)
        written += 1

    try:
        sniff(iface=iface, filter=bpf, prn=handle, store=False, count=count, timeout=timeout)
    finally:
        writer.close()
    return written
