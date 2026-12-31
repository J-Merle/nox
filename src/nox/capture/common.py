"""Conversion from scapy packets and port filtering shared by live capture and replay."""

from __future__ import annotations

from typing import Any

from scapy.layers.inet import IP, TCP
from scapy.layers.inet6 import IPv6

from nox.net.reassembly import FlowKey, TcpSegment

DEFAULT_SERVER_PORT = 5555

_FIN, _SYN, _RST = 0x01, 0x02, 0x04


def bpf_filter(server_port: int, client_port: int | None = None) -> str:
    return f"tcp port {client_port if client_port else server_port}"


def is_from_server(seg: TcpSegment, server_port: int, client_port: int | None = None) -> bool:
    """Keep server -> client traffic only (by client port when known, safer)."""
    if client_port:
        return seg.flow.dport == client_port
    return seg.flow.sport == server_port


def segment_from_packet(pkt: Any) -> TcpSegment | None:
    if TCP not in pkt:
        return None
    tcp = pkt[TCP]
    payload = bytes(tcp.payload)
    if IP in pkt:
        ip = pkt[IP]
        if ip.len:  # strip Ethernet padding
            payload = payload[: max(0, ip.len - ip.ihl * 4 - tcp.dataofs * 4)]
    elif IPv6 in pkt:
        ip = pkt[IPv6]
        if ip.plen:
            payload = payload[: max(0, ip.plen - tcp.dataofs * 4)]
    else:
        return None
    flags = int(tcp.flags)
    return TcpSegment(
        flow=FlowKey(str(ip.src), int(tcp.sport), str(ip.dst), int(tcp.dport)),
        seq=int(tcp.seq),
        payload=payload,
        syn=bool(flags & _SYN),
        fin=bool(flags & _FIN),
        rst=bool(flags & _RST),
        timestamp=float(pkt.time),
    )
