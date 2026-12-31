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

## Framing (confirmed on old and 2026-12-31 dumps)

```
frame   = varint(length) payload[length]
payload = { f3: { f1: Any } }            # Any found at path 3.1
Any     = { f1: type_url (string), f2: value (bytes) }
```

Example (`tests/fixtures/hdv_empty.hex`):

```
21                       frame length 33
1a 1f                    f3 LEN 31
  0a 1d                  f1 LEN 29
    0a 14 "type.ankama.com/csrv"  Any.type_url (20 bytes)
    12 05 08 09 18 a5 13 Any.value LEN 5 -> csrv { f1: 9, f3: 2469 }
```

- Meaning of outer `f3` / inner `f1` is unknown (maybe "event" vs "request/response").
  `nox.proto.envelope.find_any` searches depth-first so other paths still work; `--debug`
  prints the path of every message.
- Sync: capture can start mid-frame. `FrameDecoder` locks on the first complete frame whose
  payload contains a well-formed Any (not just the marker bytes), and resyncs on invalid frames.

## Game updates change names and field numbers

Between the legacy dumps and the 2026-12-31 capture, the framing and envelope stayed the same,
but the HDV message went from `iqs` to `csrv` and **every field number inside it changed**
(e.g. effect id `f1` -> `f8`). Effect ids (game data) did not change. Expect the same on each
game patch: re-record, `replay --debug`, update the field map below (see
`docs/recording-dumps.md`, section 6).

## Message types (`Any` type suffix), 2026-12-31

| Type   | Meaning                                  | Parser             | Status  |
|--------|------------------------------------------|--------------------|---------|
| `csrv` | HDV listing of one item                  | `nox.messages.hdv` | Decoded |
| `csqc` | HDV list of gids for a type (`f1` type, `f2` packed gids) | - | Guess |
| `ctbg`, `csya`, `csak`, `crfm`, `crfk`, `crfn` | Seen around HDV actions | - | Unknown |

Legacy names (old game version): `iqs` = HDV listing, `iyc` = chat.

### `csrv` - HDV listing

```
csrv {
  f1 VARINT  item type id (6 = sword, 9 = ring, 11 = boots, 16 = hat)
  f2 LEN     repeated offer
  f3 VARINT  item gid, only in the small message sent when an item is selected (no offer)
}
offer {
  f1 VARINT  offer uid (unique per object for sale)
  f2 LEN     packed varints: prices for lots [x1, x10, x100, x1000], 0 = not offered
  f3 VARINT  item type id
  f4 LEN     repeated effect (absent when the item has no effect)
  f5 VARINT  item gid
}
effect {
  f8 VARINT  effect id (see table)
  f2 VARINT  numeric value (always positive, maluses use their own id)
  f7 LEN     text value, for text effects (crafter name)
  f1 LEN     dice { f1 min, f2 max } for weapon damage lines
}
```

Legacy `iqs` layout, for reference: `iqs {f1 gid, f2 type, f3 offer}`,
`offer {f1 uid, f2 gid, f3 type, f4 effect, f5 prices x1/x10/x100}`,
`effect {f1 id, f2 text, f3 value}`.

## Effect ids

Ids match the game's effect ids. Maluses are **not** negative values: they are separate
`*_DEBUF` ids with a positive value (confirmed with Bottes de satisfaction).

| Id  | Name (`StatId`)   | Source / confidence                     |
|-----|-------------------|-----------------------------------------|
| 27  | HUNTING           | legacy, unverified                      |
| 96  | WEAPON_WATER      | dumps (weapon dice 4-8)                 |
| 97  | WEAPON_EARTH      | dumps                                   |
| 98  | WEAPON_AIR        | dumps                                   |
| 99  | WEAPON_FIRE       | dumps                                   |
| 100 | WEAPON_NEUTRAL    | guess (game effect id)                  |
| 111 | PA                | dumps (Gelano: 1 PA)                    |
| 112 | DAMAGE            | dumps                                   |
| 115 | CRIT_CHANCE       | legacy                                  |
| 117 | RANGE             | dumps, likely                           |
| 118 | STRENGTH          | dumps (annotated)                       |
| 119 | AGILITY           | legacy                                  |
| 123 | LUCK              | legacy                                  |
| 124 | WISDOM            | dumps (annotated)                       |
| 125 | VITA              | dumps                                   |
| 126 | INTEL             | dumps (annotated)                       |
| 128 | PM                | dumps (Bottes de satisfaction: 1 PM)    |
| 138 | POWER             | dumps (weapon), likely                  |
| 152 | LUCK_DEBUF        | dumps (Dora, Bottes de satisfaction)    |
| 154 | AGI_DEBUF         | dumps (Dora, Bottes de satisfaction)    |
| 155 | INTEL_DEBUF       | dumps (Bottes de satisfaction)          |
| 157 | STRENGTH_DEBUF    | dumps (Bottes de satisfaction)          |
| 174 | INIT              | legacy                                  |
| 176 | PROSPECTING       | dumps (annotated)                       |
| 178 | HEAL              | legacy                                  |
| 182 | INVOCATION        | legacy                                  |
| 210 | RES_EARTH_PCT     | legacy                                  |
| 212 | RES_AIR_PCT       | guess (210-214 = % resistances)         |
| 214 | RES_NEUTRAL_PCT   | guess                                   |
| 220 | DAMAGE_REFLECT    | legacy                                  |
| 240 | ESCAPE            | legacy                                  |
| 242 | ESCAPE_DEBUF      | legacy                                  |
| 422 | DAMAGE_EARTH      | guess (game effect ids)                 |
| 424 | DAMAGE_FIRE       | likely (Gelano exo value 6)             |
| 426 | DAMAGE_WATER      | guess (game effect ids)                 |
| 428 | DAMAGE_AIR        | guess (game effect ids)                 |
| 430 | DAMAGE_NEUTRAL    | guess (game effect ids)                 |
| 753 | TACKLE            | dumps (weapon), likely                  |
| 795 | HUNTING_WEAPON    | dumps (weapon, value 1), likely         |
| 985 | MODIFIED_BY       | dumps (text effect on an exo item)      |
| 988 | CRAFTED_BY        | dumps (text effect: crafter name)       |

Seen but unnamed: 414 (boots, value 10), 418 (Gelano / boots, values 5-6), 2825 (value 0).
The legacy code used 168 as fire damage; in the game's ids it is more likely "-AP".

## Open questions

- Names of effect ids 414, 418 and 2825; confirm the 422-430 elemental damage ids in game.
- Meaning of the outer envelope fields and of client -> server frames.
- Mapping of item type ids and gids to names.
