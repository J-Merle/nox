"""End to end: pcap file -> scapy -> reassembly -> framing -> HDV listing."""

from pathlib import Path

import pytest
from scapy.layers.inet import IP, TCP
from scapy.layers.l2 import Ether
from scapy.packet import Raw
from scapy.utils import wrpcap

from nox.capture.common import is_from_server
from nox.capture.replay import read_hex_dump, read_pcap
from nox.cli import main
from nox.messages.hdv import HdvListing
from nox.pipeline import Pipeline

FIXTURES = Path(__file__).parent / "fixtures"
SERVER, CLIENT = ("1.2.3.4", 5555), ("10.0.0.2", 50000)


def _packets(stream: bytes, size: int = 300) -> list[Ether]:
    pkts = [
        Ether()
        / IP(src=SERVER[0], dst=CLIENT[0])
        / TCP(sport=SERVER[1], dport=CLIENT[1], seq=(0xFFFFFF00 + off) % 2**32, flags="PA")
        / Raw(stream[off : off + size])
        for off in range(0, len(stream), size)
    ]
    pkts[1], pkts[2] = pkts[2], pkts[1]
    pkts.insert(4, pkts[3])
    client_noise = (
        Ether()
        / IP(src=CLIENT[0], dst=SERVER[0])
        / TCP(sport=CLIENT[1], dport=SERVER[1], seq=1, flags="PA")
        / Raw(b"\x05hello")
    )
    return [client_noise, *pkts]


def test_pcap_replay(tmp_path: Path, dora_frame: bytes, gelano_frame: bytes) -> None:
    pcap = tmp_path / "capture.pcap"
    wrpcap(str(pcap), _packets(b"tail-of-previous" + dora_frame + gelano_frame))

    pipeline = Pipeline()
    listings = [
        m.parsed
        for seg in read_pcap(pcap)
        if is_from_server(seg, SERVER[1])
        for m in pipeline.feed_segment(seg)
    ]
    assert [(lst.gid, len(lst.items)) for lst in listings if isinstance(lst, HdvListing)] == [
        (703, 30),
        (2469, 164),
    ]


def test_cli_replay_hex(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["replay", str(FIXTURES / "hdv_dora.hex"), "--top", "1"]) == 0
    out = capsys.readouterr().out
    assert "gid=703" in out
    assert "12,999" in out


def test_save_hex_roundtrip(tmp_path: Path, dora_frame: bytes) -> None:
    assert main(["replay", str(FIXTURES / "hdv_dora.hex"), "--save-hex", str(tmp_path)]) == 0
    [saved] = tmp_path.glob("*_csrv.hex")
    assert read_hex_dump(saved) == dora_frame
