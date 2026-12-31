# Copilot instructions

Read [AGENTS.md](../AGENTS.md) first: architecture, commands and recipes live there.

Key rules:

- Python 3.12+, managed with `uv`. Validate with `uv run ruff check .`, `uv run mypy`,
  `uv run pytest` (all offline).
- Layering: capture -> net -> proto -> messages -> domain -> pipeline -> cli. Only `capture/`
  imports scapy; only `cli.py`/`output/` print.
- Never `assert` on network bytes; raise `DecodeError`.
- Protocol knowledge goes in `docs/protocol.md`; every decoder change needs a `.hex` fixture
  in `tests/fixtures/` (see `docs/recording-dumps.md`). Never commit personal data from captures.
- `legacy/` is read-only reference code.
