# Recording dumps

Dumps are how we debug, write regression tests, and update the decoder after a game patch.
Never edit code from memory of the protocol: record, inspect, then change.

## 1. Prerequisites

- **Windows**: [Npcap](https://npcap.com) installed; terminal run as administrator.
- **Linux**: root, or capabilities on the venv Python (see README).
- Optional: [Wireshark](https://www.wireshark.org/) (ships `dumpcap`/`tshark`).

## 2. Find the connection

The game server port is `5555`. The client (local) port is the most reliable filter:

```powershell
netstat -ano | findstr :5555      # Windows: local address column holds the client port
```
```sh
ss -tnp | grep 5555               # Linux
```

Pick the interface with `uv run nox ifaces`. `--iface` accepts its name (e.g. "Ethernet",
"Wi-Fi"), its IP address, its description or its Npcap device name (`\Device\NPF_{...}`).

## 3. Record

Start recording **before** the action you want to capture, do the action, then Ctrl+C.

```sh
uv run nox record captures/2026-12-31_hdv-dora.pcap --iface "Ethernet" --port 51234
uv run nox record captures/login.pcap --duration 30     # time limited
```

`record` stores raw packets for **both directions** (unlike `live`, which decodes
server -> client only). `captures/` and `*.pcap(ng)` are git-ignored.

Alternative with Wireshark: capture filter `tcp port 5555`, save as `.pcapng`.
CLI: `dumpcap -i <iface> -f "tcp port 5555" -w captures/x.pcapng`.

Naming: `YYYY-MM-DD_<feature>-<what>.pcap`, e.g. `2026-12-31_hdv-gelano.pcap`.
Write down the in-game action and game version next to the file.

## 4. Inspect

```sh
uv run nox replay captures/x.pcap --debug --top 0     # every frame as a protobuf tree
uv run nox -v replay captures/x.pcap                  # resync / unhandled-type logs
```

`--debug` prints for each frame: flow, type URL, envelope path and a generic field tree.
Compare it against the field maps in [protocol.md](protocol.md).

## 5. Turn a dump into a test fixture

Fixtures must be **small** and **free of personal data**.

1. Export every decoded message of a capture as `.hex` files:
   ```sh
   uv run nox replay captures/x.pcap --save-hex captures/hex
   ```
   This writes `captures/hex/0001_<type>.hex`, `0002_<type>.hex`... Each file holds one complete
   frame (length prefix included) with a header comment. `--save-hex` also works with `live`.
2. Pick the file(s) you need (e.g. `*_csrv.hex` for HDV listings), copy them to
   `tests/fixtures/<name>.hex` and fill in the `TODO` header line: game version, in-game action,
   values seen on screen.
3. Check it decodes: `uv run nox replay tests/fixtures/<name>.hex --top 0`.
4. Add assertions in the matching test (e.g. `tests/test_hdv.py`) on values you can verify
   in game (prices, stats). Prefer `.hex` over `.pcap` fixtures; use a tiny `.pcap` only
   for TCP-level bugs (`!tests/fixtures/*.pcap` is allowed by `.gitignore`).

Alternative: Wireshark *Follow > TCP Stream*, server -> client direction, "Show data as: Raw",
copy the bytes of one frame into a `.hex` file.

**Anonymize**: no chat messages, account names, character names or IPs you do not want
public. Text effects (e.g. crafter names) are acceptable only if already public in game; when
in doubt, replace the bytes with same-length text (protobuf lengths must stay valid).

## 6. After a game patch

Symptoms: no output, `Lost stream sync` warnings, parse errors, wrong values.

1. Record the same action as an existing fixture (e.g. open the same HDV item).
2. `replay --debug` both the old fixture and the new capture; diff the trees.
3. Typical changes: renamed type suffix (`iqs` -> `csrv` on 2026-12-31), renumbered fields,
   new envelope path. Update the parser / registry and `docs/protocol.md`.
4. Add the new dump as a fixture and keep old fixtures only if the old format still matters.
