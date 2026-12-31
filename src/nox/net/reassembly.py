"""Rebuild ordered TCP byte streams from captured segments."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

log = logging.getLogger(__name__)

SEQ_MOD = 1 << 32
DEFAULT_MAX_PENDING_BYTES = 256 * 1024
# A sniffer can miss a packet the endpoint did receive: it is never retransmitted, so give up
# waiting for it after this many seconds (based on capture timestamps).
DEFAULT_GAP_TIMEOUT = 2.0


@dataclass(frozen=True, slots=True)
class FlowKey:
    src: str
    sport: int
    dst: str
    dport: int

    def __str__(self) -> str:
        return f"{self.src}:{self.sport} -> {self.dst}:{self.dport}"


@dataclass(frozen=True, slots=True)
class TcpSegment:
    flow: FlowKey
    seq: int
    payload: bytes
    syn: bool = False
    fin: bool = False
    rst: bool = False
    timestamp: float = 0.0


@dataclass(frozen=True, slots=True)
class StreamChunk:
    flow: FlowKey
    data: bytes
    # True when bytes were lost right before this chunk (stream must be resynchronized).
    gap: bool = False


@dataclass(slots=True)
class _FlowState:
    next_seq: int | None = None
    pending: dict[int, bytes] = field(default_factory=dict)
    pending_bytes: int = 0
    # Capture time since which buffered data has been waiting for a missing segment.
    stalled_since: float | None = None


def seq_diff(a: int, b: int) -> int:
    """Signed distance ``a - b`` in 32-bit sequence space."""
    return (a - b + (1 << 31)) % SEQ_MOD - (1 << 31)


class TcpReassembler:
    """Per-flow in-order delivery, handling out-of-order segments and retransmissions."""

    def __init__(
        self,
        max_pending_bytes: int = DEFAULT_MAX_PENDING_BYTES,
        gap_timeout: float = DEFAULT_GAP_TIMEOUT,
    ) -> None:
        self._flows: dict[FlowKey, _FlowState] = {}
        self._max_pending_bytes = max_pending_bytes
        self._gap_timeout = gap_timeout

    def feed(self, seg: TcpSegment) -> list[StreamChunk]:
        state = self._flows.setdefault(seg.flow, _FlowState())
        chunks: list[StreamChunk] = []

        if seg.syn:
            state.next_seq = (seg.seq + 1) % SEQ_MOD
            state.pending.clear()
            state.pending_bytes = 0
            state.stalled_since = None
        elif seg.payload:
            if state.next_seq is None:
                # Capture started mid-connection: take this segment as the start.
                state.next_seq = seg.seq
            self._add(state, seg.seq, seg.payload)
            chunks = self._drain(seg.flow, state, seg.timestamp)

        if seg.fin or seg.rst:
            del self._flows[seg.flow]
        return chunks

    def _add(self, state: _FlowState, seq: int, payload: bytes) -> None:
        assert state.next_seq is not None
        if seq_diff(seq, state.next_seq) + len(payload) <= 0:
            return  # retransmission of already delivered data
        existing = state.pending.get(seq)
        if existing is not None and len(existing) >= len(payload):
            return
        state.pending_bytes += len(payload) - (len(existing) if existing else 0)
        state.pending[seq] = payload

    def _drain(self, flow: FlowKey, state: _FlowState, now: float) -> list[StreamChunk]:
        assert state.next_seq is not None
        chunks: list[StreamChunk] = []
        gap = False
        while state.pending:
            progressed = False
            for seq in list(state.pending):
                payload = state.pending[seq]
                offset = seq_diff(state.next_seq, seq)
                if offset < 0:
                    continue
                self._pop(state, seq)
                progressed = True
                if offset < len(payload):
                    data = payload[offset:]
                    chunks.append(StreamChunk(flow, data, gap))
                    gap = False
                    state.next_seq = (state.next_seq + len(data)) % SEQ_MOD
            if progressed:
                continue
            timed_out = (
                state.stalled_since is not None and now - state.stalled_since > self._gap_timeout
            )
            if state.pending_bytes <= self._max_pending_bytes and not timed_out:
                break
            # Missing data never arrived: skip to the earliest buffered segment.
            earliest = min(state.pending, key=lambda s: seq_diff(s, state.next_seq or 0))
            log.warning(
                "%s: %d bytes lost, skipping ahead", flow, seq_diff(earliest, state.next_seq)
            )
            state.next_seq = earliest
            state.stalled_since = None
            gap = True
        if not state.pending:
            state.stalled_since = None
        elif state.stalled_since is None:
            state.stalled_since = now
        return chunks

    @staticmethod
    def _pop(state: _FlowState, seq: int) -> None:
        state.pending_bytes -= len(state.pending.pop(seq))
