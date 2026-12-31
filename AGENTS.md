# AGENTS.md

Guidance for AI coding agents (and humans) working on Nox.

## What this is

A Python CLI that sniffs Dofus game traffic (Windows + Linux) and decodes server messages,
starting with HDV (auction house) listings ranked by stat efficiency. `legacy/` holds the
original C prototype: reference only, never modify or build it.

## Commands (run from repo root)

```sh
uv sync                                   # install deps (.venv)
uv run ruff check . && uv run ruff format --check .
uv run mypy                               # strict, covers src/ and tests/
uv run pytest                             # offline only, no capture privileges needed
uv run nox replay tests/fixtures/hdv_dora.hex # quick end-to-end smoke check
```

Live capture (`nox live` / `nox record`) needs Npcap + admin on Windows or root/CAP_NET_RAW on
Linux. Agents should not rely on it; use `replay` with fixtures.

## Architecture (`src/nox/`)

Data flows strictly downward; lower layers never import higher ones.

| Layer        | Module                    | Role                                                   |
|--------------|---------------------------|--------------------------------------------------------|
| capture      | `capture/live.py`, `replay.py`, `common.py` | scapy -> `TcpSegment`; only place importing scapy |
| net          | `net/reassembly.py`       | per-flow TCP reassembly -> ordered `StreamChunk`s       |
| proto        | `proto/framing.py`        | varint length-prefixed frames, resync                  |
|              | `proto/envelope.py`       | find `Any(type_url, value)` in a frame                 |
|              | `proto/wire.py`           | schema-less protobuf decoder (`Message`, `DecodeError`) |
| messages     | `messages/registry.py`, `hdv.py` | type suffix (`"csrv"`) -> typed parser            |
| domain       | `domain/`                 | `Item`, `Effect`, `StatId`, scoring, resale (pure)     |
| orchestration| `pipeline.py`             | wires layers, returns `DecodedMessage`s (UI-agnostic)   |
| UI           | `cli.py`, `output/console.py` | argparse + text rendering only                     |

Keep the core (`net`, `proto`, `messages`, `domain`, `pipeline`) free of printing and scapy so
a GUI can reuse it later.

## Conventions

- Python >= 3.12, full type hints, `mypy --strict` clean, ruff (line length 100).
- Frozen `slots=True` dataclasses for data; no global mutable state except `registry`.
- Malformed bytes raise `nox.proto.wire.DecodeError`; never `assert` on network data.
  The pipeline catches parser errors so one bad message never stops a capture.
- Use `logging` (`log = logging.getLogger(__name__)`) in the core, `print` only in `cli.py`.
- Comments only where the protocol is non-obvious; protocol facts go in `docs/protocol.md`.
- Do not add the PyPI `nox` (test runner) package: it clashes with this project's name.

## Recipes

**Add a message type**
1. Record a dump and inspect it: `uv run nox replay <file> --debug` (see `docs/recording-dumps.md`).
2. Create `src/nox/messages/<feature>.py` with a frozen dataclass and a parser
   decorated with `@registry.register("<suffix>")`, using `Message` accessors.
3. Import the module in `src/nox/messages/__init__.py` so it registers.
4. Render it in `cli.py` `Printer.handle` (and `output/console.py`).
5. Add a `.hex` fixture + tests; document fields in `docs/protocol.md`.

**Add / rename a stat**: edit `StatId` in `domain/stats.py` and the table in `docs/protocol.md`.
Scoring weights live in `domain/scoring.py` (`DEFAULT_WEIGHTS`); resale rules (tax,
similar-power band, median ratio) in `domain/resale.py`. Maluses must be listed in `DEBUFF_IDS`.

## Tests and fixtures

- Fixtures in `tests/fixtures/*.hex`: server -> client stream bytes, `#` comments, header
  explaining origin. Small and anonymized (no chat, account or character data).
- Every protocol change needs a fixture proving it. Assert on values verified in game.
- Tests must stay offline and pass on both Windows and Linux (CI is manual-only for now: run `uv run pytest` locally).

## Git

- Work on `python-rebuild` (or branches from it); `master` holds the legacy C version.
- Never commit captures outside `tests/fixtures/` (`captures/` is git-ignored).
