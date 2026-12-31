# Dofus protocol notes

Reverse-engineering knowledge base. Update it whenever a field is identified or the protocol
changes (game patch). Evidence lives in `tests/fixtures/` and `legacy/analyse/`.

Notation: `f3` = protobuf field number 3. `LEN` = length-delimited, `VARINT` = varint.

## Transport

- TCP, game server port **5555**. Only server -> client traffic is decoded so far.
- TCP segments are reassembled per flow by sequence number (`nox.net.reassembly`).
  A segment missed by the sniffer is never retransmitted: after 2 s (or 256 KiB buffered) the
  hole is skipped and the frame decoder resynchronizes.
  The legacy C code assumed "a 1448-byte segment means more follows", which is wrong in general.

## Framing (confirmed on both fixtures)

```
frame   = varint(length) payload[length]
payload = { f3: { f1: Any } }            # Any found at path 3.1
Any     = { f1: type_url (string), f2: value (bytes) }
```

Example (`tests/fixtures/dora.hex`):

```
e9 07                    frame length 1001
1a e6 07                 f3 LEN 998
  0a e3 07               f1 LEN 995
    0a 13 "type.ankama.com/iqs"   Any.type_url (19 bytes)
    12 cb 07 ...         Any.value LEN 971 -> iqs message
```

- Meaning of outer `f3` / inner `f1` is unknown (maybe "event" vs "request/response").
  `nox.proto.envelope.find_any` searches depth-first so other paths still work; `--debug`
  prints the path of every message.
- Sync: capture can start mid-frame. `FrameDecoder` locks on the first complete frame whose
  payload contains a well-formed Any (not just the marker bytes), and resyncs on invalid frames.

## Message types (`Any` type suffix)

| Type  | Meaning                         | Parser                  | Status        |
|-------|---------------------------------|-------------------------|---------------|
| `iqs` | HDV listing of one item         | `nox.messages.hdv`      | Decoded       |
| `iyc` | Chat message                    | -                       | Seen (legacy) |

The 3-letter names look obfuscated and may change between game versions.

### `iqs` - HDV listing

```
iqs {
  f1 VARINT  item gid (generic item id, e.g. 6481)
  f2 VARINT  item type id (16 = hat?, 9 = ring?)
  f3 LEN     repeated offer
}
offer {
  f1 VARINT  offer uid (unique per object for sale)
  f2 VARINT  item gid (same as iqs.f1)
  f3 VARINT  item type id
  f4 LEN     repeated effect
  f5 LEN     packed varints: prices for lots [x1, x10, x100], 0 = not offered
}
effect {
  f1 VARINT  effect id (see table)
  f2 LEN     text value, for text effects (e.g. crafter name)
  f3 VARINT  numeric value
}
```

## Effect ids

| Id  | Name (`StatId`)   | Source / confidence             |
|-----|-------------------|---------------------------------|
| 27  | HUNTING           | legacy, unverified              |
| 111 | PA                | dumps (Gelano: 1 PA)            |
| 112 | DAMAGE            | dumps                           |
| 115 | CRIT_CHANCE       | legacy                          |
| 117 | RANGE             | dumps, likely                   |
| 118 | STRENGTH          | dumps (annotated)               |
| 119 | AGILITY           | legacy                          |
| 123 | LUCK              | legacy                          |
| 124 | WISDOM            | dumps (annotated)               |
| 125 | VITA              | dumps                           |
| 126 | INTEL             | dumps (annotated)               |
| 128 | PM                | dumps, likely                   |
| 154 | AGI_DEBUF         | legacy                          |
| 155 | INTEL_DEBUF       | legacy                          |
| 168 | DAMAGE_FIRE       | legacy, unverified              |
| 174 | INIT              | legacy                          |
| 176 | PROSPECTING       | dumps (annotated)               |
| 178 | HEAL              | legacy                          |
| 182 | INVOCATION        | legacy                          |
| 210 | RES_EARTH_PCT     | legacy                          |
| 212 | RES_AIR_PCT       | guess (210-214 = % resistances) |
| 214 | RES_NEUTRAL_PCT   | guess                           |
| 220 | DAMAGE_REFLECT    | legacy                          |
| 240 | ESCAPE            | legacy                          |
| 242 | ESCAPE_DEBUF      | legacy                          |
| 985 | CRAFTED_BY        | dumps (text effect)             |

## Open questions

- Encoding of negative stat values (maluses): int32 (10-byte varint) or sint32 (zigzag)?
  Currently decoded as int32. Capture an item with a malus to confirm.
- Meaning of the outer envelope fields and of client -> server frames.
- Mapping of item type ids and gids to names.
