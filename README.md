# Nox

Analyzes the network traffic of the Dofus game client to find the most cost-efficient offers
in the auction house (HDV). Runs on **Windows** and **Linux**.

> The original Linux-only C prototype is kept in [`legacy/`](legacy/) for reference.

## How it works

```
capture (scapy) -> TCP reassembly -> length-prefixed frames -> protobuf Any -> typed parsers -> output
```

Server messages are Protocol Buffers wrapped in `google.protobuf.Any`
(`type.ankama.com/<type>`). HDV listings (`csrv`) are decoded into items, each scored by
weighted stats (`power`) per kama (`efficiency`). Details in [docs/protocol.md](docs/protocol.md).

## Install

Requirements: Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```sh
uv sync
```

Live capture also needs:

- **Windows**: [Npcap](https://npcap.com) installed (default options), and a terminal
  **run as administrator**.
- **Linux**: run as root, or give the venv Python raw-socket capabilities:
  `sudo setcap cap_net_raw,cap_net_admin=eip "$(readlink -f .venv/bin/python)"`.

Offline replay needs neither.

## Usage

```sh
uv run nox ifaces                          # list capture interfaces
uv run nox live --iface "Ethernet" --port 51234   # --iface: name or IP
uv run nox replay tests/fixtures/hdv_dora.hex  # .hex stream dumps, .pcap or .pcapng
uv run nox record captures/hdv.pcap --duration 60
```

- `--port`: the client's local port of the game connection (safer filter). Find it with
  `netstat -ano | findstr :5555` (Windows) or `ss -tnp | grep 5555` (Linux).
- `--top N`: offers shown per listing (`0` = all). `--debug`: dump every decoded message.
- `--save-hex DIR`: save every decoded message as a `.hex` test fixture.
- `-v` (before the sub-command): debug logs, e.g. stream resync and unhandled types.

To record and curate dumps for debugging, tests or protocol updates, see
[docs/recording-dumps.md](docs/recording-dumps.md).

## Development

```sh
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest
```

See [AGENTS.md](AGENTS.md) for architecture and conventions.
