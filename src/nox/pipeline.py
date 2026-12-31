"""Glue: TCP segments -> byte streams -> frames -> Any -> typed messages.

UI-independent so the CLI (and a future GUI) only consume ``DecodedMessage`` objects.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from nox.messages import MessageRegistry
from nox.messages import registry as default_registry
from nox.net.reassembly import FlowKey, TcpReassembler, TcpSegment
from nox.proto.envelope import AnyMessage, find_any
from nox.proto.framing import FrameDecoder
from nox.proto.wire import DecodeError

log = logging.getLogger(__name__)

STREAM_FLOW = FlowKey("stream", 0, "stream", 0)


@dataclass(frozen=True, slots=True)
class DecodedMessage:
    flow: FlowKey
    frame: bytes
    any: AnyMessage | None
    # Parser result, or None when the type is unknown or parsing failed.
    parsed: Any = None
    error: str | None = None


class Pipeline:
    def __init__(self, registry: MessageRegistry | None = None) -> None:
        self._registry = registry or default_registry
        self._reassembler = TcpReassembler()
        self._decoders: dict[FlowKey, FrameDecoder] = {}

    def feed_segment(self, seg: TcpSegment) -> list[DecodedMessage]:
        messages: list[DecodedMessage] = []
        for chunk in self._reassembler.feed(seg):
            messages += self.feed_stream(chunk.data, chunk.flow, gap=chunk.gap)
        if seg.fin or seg.rst:
            self._decoders.pop(seg.flow, None)
        return messages

    def feed_stream(
        self, data: bytes, flow: FlowKey = STREAM_FLOW, gap: bool = False
    ) -> list[DecodedMessage]:
        """Feed already-ordered stream bytes (e.g. from a hex dump)."""
        decoder = self._decoders.setdefault(flow, FrameDecoder())
        if gap:
            decoder.reset()
        return [self._decode(flow, frame) for frame in decoder.feed(data)]

    def _decode(self, flow: FlowKey, frame: bytes) -> DecodedMessage:
        any_msg = find_any(frame)
        if any_msg is None:
            return DecodedMessage(flow, frame, None)
        parser = self._registry.get(any_msg.type_name)
        if parser is None:
            return DecodedMessage(flow, frame, any_msg)
        try:
            return DecodedMessage(flow, frame, any_msg, parser(any_msg.value))
        except DecodeError as exc:
            log.warning("Failed to parse %s: %s", any_msg.type_name, exc)
            return DecodedMessage(flow, frame, any_msg, error=str(exc))
