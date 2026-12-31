"""Item effect (stat) ids as found in HDV messages.

Ids are the decoded varint values. Names marked "legacy" come from the original C prototype
(legacy/main.c); others were identified from captured dumps. See docs/protocol.md.
"""

from __future__ import annotations

from enum import IntEnum


class StatId(IntEnum):
    HUNTING = 27  # legacy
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
    AGI_DEBUF = 154  # legacy
    INTEL_DEBUF = 155  # legacy
    DAMAGE_FIRE = 168  # legacy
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
    CRAFTED_BY = 985  # text effect: crafter name


def stat_label(stat_id: int) -> str:
    try:
        return StatId(stat_id).name
    except ValueError:
        return f"#{stat_id}"
