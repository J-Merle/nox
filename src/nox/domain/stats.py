"""Item effect (stat) ids as found in HDV messages.

Ids are the decoded varint values; they match the game's effect ids. Names marked "legacy" come
from the original C prototype (legacy/main.c); others were identified from captured dumps.
Maluses use their own ``*_DEBUF`` id with a positive value. See docs/protocol.md.
"""

from __future__ import annotations

from enum import IntEnum


class StatId(IntEnum):
    HUNTING = 27  # legacy
    WEAPON_WATER = 96  # weapon damage line (dice)
    WEAPON_EARTH = 97
    WEAPON_AIR = 98
    WEAPON_FIRE = 99
    WEAPON_NEUTRAL = 100
    PA = 111  # Action points
    DAMAGE = 112
    CRIT_CHANCE = 115
    RANGE = 117
    STRENGTH = 118
    AGILITY = 119
    LUCK = 123
    WISDOM = 124
    VITA = 125
    INTEL = 126
    PM = 128  # Movement points
    POWER = 138  # % damage
    LUCK_DEBUF = 152
    AGI_DEBUF = 154
    INTEL_DEBUF = 155
    STRENGTH_DEBUF = 157
    INIT = 174  # legacy
    PROSPECTING = 176
    HEAL = 178  # legacy
    INVOCATION = 182
    RES_EARTH_PCT = 210
    RES_AIR_PCT = 212
    RES_NEUTRAL_PCT = 214
    DAMAGE_REFLECT = 220  # legacy
    ESCAPE = 240  # legacy
    ESCAPE_DEBUF = 242  # legacy
    DAMAGE_EARTH = 422  # likely (game effect ids, Gelano exo "#424 6")
    DAMAGE_FIRE = 424
    DAMAGE_WATER = 426
    DAMAGE_AIR = 428
    DAMAGE_NEUTRAL = 430
    TACKLE = 753
    HUNTING_WEAPON = 795
    MODIFIED_BY = 985  # text effect: name of who modified (smithmagic) the item
    CRAFTED_BY = 988  # text effect: crafter name


DEBUFF_IDS = frozenset(
    {
        StatId.LUCK_DEBUF,
        StatId.AGI_DEBUF,
        StatId.INTEL_DEBUF,
        StatId.STRENGTH_DEBUF,
        StatId.ESCAPE_DEBUF,
    }
)


def stat_label(stat_id: int) -> str:
    try:
        return StatId(stat_id).name
    except ValueError:
        return f"#{stat_id}"
