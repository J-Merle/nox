from nox.net.reassembly import FlowKey, TcpReassembler, TcpSegment

FLOW = FlowKey("1.2.3.4", 5555, "10.0.0.2", 50000)


def seg(seq: int, payload: bytes, t: float = 0.0, **flags: bool) -> TcpSegment:
    return TcpSegment(FLOW, seq % 2**32, payload, timestamp=t, **flags)


def collect(reassembler: TcpReassembler, *segments: TcpSegment) -> bytes:
    return b"".join(c.data for s in segments for c in reassembler.feed(s))


def test_out_of_order_and_retransmit() -> None:
    r = TcpReassembler()
    data = collect(r, seg(100, b"abc"), seg(106, b"ghi"), seg(103, b"def"), seg(100, b"abcdef"))
    assert data == b"abcdefghi"


def test_partial_overlap_is_trimmed() -> None:
    r = TcpReassembler()
    assert collect(r, seg(0, b"abcd"), seg(2, b"cdef")) == b"abcdef"


def test_sequence_wraparound() -> None:
    r = TcpReassembler()
    assert collect(r, seg(2**32 - 2, b"ab"), seg(0, b"cd")) == b"abcd"


def test_syn_sets_initial_sequence() -> None:
    r = TcpReassembler()
    assert collect(r, seg(41, b"", syn=True), seg(43, b"b"), seg(42, b"a")) == b"ab"


def test_lost_segment_skipped_when_buffer_full() -> None:
    r = TcpReassembler(max_pending_bytes=4)
    assert collect(r, seg(0, b"aa")) == b"aa"
    assert r.feed(seg(10, b"xxx")) == []
    chunks = r.feed(seg(13, b"yy"))
    assert [(c.data, c.gap) for c in chunks] == [(b"xxx", True), (b"yy", False)]


def test_lost_segment_skipped_after_timeout() -> None:
    r = TcpReassembler(gap_timeout=1.0)
    assert collect(r, seg(0, b"aa", t=0.0), seg(10, b"xxx", t=0.5)) == b"aa"
    assert r.feed(seg(20, b"zz", t=1.0)) == []
    chunks = r.feed(seg(30, b"w", t=1.6))
    assert [(c.data, c.gap) for c in chunks] == [(b"xxx", True)]
