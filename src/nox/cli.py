"""Command line interface: ``nox ifaces | live | replay | record``."""

from __future__ import annotations

import argparse
import io
import logging
import os
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TextIO

from nox.capture.common import DEFAULT_SERVER_PORT, bpf_filter, is_from_server
from nox.messages.hdv import HdvListing
from nox.net.reassembly import FlowKey, TcpSegment
from nox.output.console import Style, format_debug, format_listing
from nox.output.hexdump import HexSaver
from nox.pipeline import DecodedMessage, Pipeline

log = logging.getLogger("nox")

CAPTURE_HELP = (
    "Live capture needs Npcap on Windows (https://npcap.com, run the terminal as administrator)"
    " or root / CAP_NET_RAW on Linux. See README.md."
)


class Printer:
    def __init__(
        self,
        top: int,
        debug: bool,
        out: TextIO | None = None,
        saver: HexSaver | None = None,
        style: Style | None = None,
        min_profit: int = 1,
        min_margin: float = 0.0,
    ) -> None:
        self.top = top
        self.debug = debug
        self.out = out if out is not None else sys.stdout
        self.saver = saver
        self.style = style if style is not None else Style(False)
        self.min_profit = min_profit
        self.min_margin = min_margin

    def handle(self, msg: DecodedMessage) -> None:
        if self.saver is not None:
            path = self.saver.save(msg)
            log.info("Saved %s", path)
        if self.debug:
            print(format_debug(msg, self.style), file=self.out)
        if isinstance(msg.parsed, HdvListing):
            if msg.parsed.items:
                text = format_listing(
                    msg.parsed,
                    self.top,
                    style=self.style,
                    min_profit=self.min_profit,
                    min_margin=self.min_margin,
                )
                print(text, file=self.out)
        elif msg.any is not None and msg.parsed is None and msg.error is None:
            log.debug("Unhandled message type %s", msg.any.type_name)
        self.out.flush()


def _use_color(no_color: bool) -> bool:
    if no_color or "NO_COLOR" in os.environ or not sys.stdout.isatty():
        return False
    if sys.platform == "win32":
        import ctypes

        # Enable ANSI escape sequences in the classic Windows console.
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    return True


def _printer(args: argparse.Namespace) -> Printer:
    saver = HexSaver(args.save_hex) if args.save_hex else None
    return Printer(
        args.top,
        args.debug,
        saver=saver,
        style=Style(_use_color(args.no_color)),
        min_profit=args.min_profit,
        min_margin=args.min_margin / 100,
    )


def _segment_handler(
    args: argparse.Namespace, pipeline: Pipeline, printer: Printer
) -> Callable[[TcpSegment], None]:
    def on_segment(seg: TcpSegment) -> None:
        if not is_from_server(seg, args.server_port, args.port):
            return
        for msg in pipeline.feed_segment(seg):
            printer.handle(msg)

    return on_segment


def cmd_ifaces(args: argparse.Namespace) -> int:
    from nox.capture.live import list_interfaces

    for iface in list_interfaces():
        print(f"{iface.name:<40} {iface.ip:<16} {iface.description}")
    return 0


def cmd_live(args: argparse.Namespace) -> int:
    from nox.capture.live import capture_live

    pipeline = Pipeline()
    printer = _printer(args)
    bpf = bpf_filter(args.server_port, args.port)
    if not args.port:
        log.warning(
            "No --port given: filtering on server port %d only. Find the client port with"
            " 'netstat -ano | findstr :%d' (Windows) or 'ss -tnp | grep %d' (Linux).",
            args.server_port,
            args.server_port,
            args.server_port,
        )
    print(f"Capturing on {args.iface or 'default interface'} ({bpf}), Ctrl+C to stop", flush=True)
    try:
        capture_live(
            _segment_handler(args, pipeline, printer),
            bpf=bpf,
            iface=args.iface,
            timeout=args.duration,
        )
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    except (PermissionError, OSError, RuntimeError) as exc:
        print(f"Capture failed: {exc}\n{CAPTURE_HELP}", file=sys.stderr)
        return 2
    return 0


def cmd_replay(args: argparse.Namespace) -> int:
    from nox.capture.replay import is_hex_dump, read_hex_dump, read_pcap

    printer = _printer(args)
    for path in args.files:
        pipeline = Pipeline()
        if is_hex_dump(path):
            flow = FlowKey(path.name, 0, "hex", 0)
            for msg in pipeline.feed_stream(read_hex_dump(path), flow):
                printer.handle(msg)
        else:
            on_segment = _segment_handler(args, pipeline, printer)
            for seg in read_pcap(path):
                on_segment(seg)
    return 0


def cmd_record(args: argparse.Namespace) -> int:
    from nox.capture.live import record

    bpf = bpf_filter(args.server_port, args.port)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    print(f"Recording {bpf} to {args.output}, Ctrl+C to stop", flush=True)
    try:
        count = record(
            args.output, bpf=bpf, iface=args.iface, count=args.count, timeout=args.duration
        )
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    except (PermissionError, OSError, RuntimeError) as exc:
        print(f"Capture failed: {exc}\n{CAPTURE_HELP}", file=sys.stderr)
        return 2
    print(f"{count} packets written to {args.output}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="nox", description=__doc__)
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    sub = parser.add_subparsers(dest="command", required=True)

    ports = argparse.ArgumentParser(add_help=False)
    ports.add_argument("--server-port", type=int, default=DEFAULT_SERVER_PORT)
    ports.add_argument("--port", type=int, help="client (local) port of the game connection")

    display = argparse.ArgumentParser(add_help=False)
    display.add_argument("--top", type=int, default=5, help="offers shown per listing, 0 = all")
    display.add_argument("--debug", action="store_true", help="dump every decoded message")
    display.add_argument(
        "--save-hex",
        type=Path,
        metavar="DIR",
        help="save every decoded message as a .hex fixture in DIR",
    )
    display.add_argument(
        "--min-profit",
        type=int,
        default=1,
        metavar="KAMAS",
        help="only show resale deals earning at least KAMAS after tax (default 1)",
    )
    display.add_argument(
        "--min-margin",
        type=float,
        default=0.0,
        metavar="PCT",
        help="only show resale deals with profit >= PCT %% of the purchase price (default 0)",
    )
    display.add_argument("--no-color", action="store_true", help="disable coloured output")

    iface = argparse.ArgumentParser(add_help=False)
    iface.add_argument("--iface", help="interface name, IP or description (see 'nox ifaces')")
    iface.add_argument("--duration", type=float, help="stop after N seconds")

    sub.add_parser("ifaces", help="list capture interfaces").set_defaults(func=cmd_ifaces)

    live = sub.add_parser("live", parents=[ports, display, iface], help="analyze live traffic")
    live.set_defaults(func=cmd_live)

    replay = sub.add_parser(
        "replay", parents=[ports, display], help="analyze .pcap/.pcapng or .hex dumps"
    )
    replay.add_argument("files", nargs="+", type=Path)
    replay.set_defaults(func=cmd_replay)

    rec = sub.add_parser("record", parents=[ports, iface], help="record traffic to .pcap")
    rec.add_argument("output", type=Path, help="e.g. captures/hdv-ring.pcap")
    rec.add_argument("--count", type=int, default=0, help="stop after N packets")
    rec.set_defaults(func=cmd_record)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(errors="replace")
    try:
        return int(args.func(args))
    except KeyboardInterrupt:
        return 130
