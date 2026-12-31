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


def resolve_interface(value: str | None) -> Any:
    """Return the scapy interface matching a name, IP, description or Npcap device name.

    The interface object (not its name) is handed to scapy, so scapy does not have to look
    the name up again: that lookup can fail on Windows for names it just listed.
    """
    if value is None:
        return None
    ifaces = list(get_working_ifaces())
    wanted = value.casefold()
    for attr in ("name", "ip", "network_name", "description"):
        for iface in ifaces:
            if str(getattr(iface, attr, "") or "").casefold() == wanted:
                return iface
    names = ", ".join(f"{i.name} ({i.ip or 'no IP'})" for i in ifaces)
    raise ValueError(f"Interface {value!r} not found. Available: {names}")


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

    sniff(iface=resolve_interface(iface), filter=bpf, prn=handle, store=False, timeout=timeout)


def record(
    path: Path,
    *,
    bpf: str,
    iface: str | None = None,
    count: int = 0,
    timeout: float | None = None,
) -> int:
    """Write raw packets (both directions) to a .pcap file. Returns the packet count."""
    resolved = resolve_interface(iface)
    written = 0
    # Created on the first packet so a failed capture leaves no empty file behind.
    writer: Any = None

    def handle(pkt: Any) -> None:
        nonlocal written, writer
        if writer is None:
            writer = PcapWriter(str(path), sync=True)
        writer.write(pkt)
        written += 1

    try:
        sniff(iface=resolved, filter=bpf, prn=handle, store=False, count=count, timeout=timeout)
    finally:
        if writer is not None:
            writer.close()
    return written
