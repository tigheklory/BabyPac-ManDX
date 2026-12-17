"""Prompt 0032 reference for Baby Pac-Man: the verified Namco model applied to Baby Pac-Man.

Independent of the MC6809 code: it reuses tools/ai/namco_reference.py, which reproduces the
original Pac-Man decisions recorded in MAME, and adds only the documented adaptations:

- Tiles: Namco converts pixels to tiles with >> 3 ($2018). Baby Pac-Man corridors are not on
  an 8-pixel grid, so the same conversion is applied to portrait sprite centers:
  col = (184 - native Y) >> 3, row = (native X - 24) >> 3.
- Namco tile bytes: row + $40 and $40 - col (columns grow to the left, as in Pac-Man), so
  Namco's byte and 16-bit arithmetic, including the facing-up error, applies unchanged.
- Legal ways: the Baby Pac-Man corridor record's route entry for that direction is nonzero.
  With no legal way except back, the ghost reverses (Pac-Man's maze has no such dead end).
- Scatter corners placed as in Pac-Man relative to the maze: Binky (21, -3), Sly (0, 28),
  Pippy (2, -3), Dinky (23, 28) in (col, row).
- Identity: Binky = Blinky (record 0), Sly = Clyde (1), Pippy = Pinky (2), Dinky = Inky (3) in
  namco-ai-build-01 (Prompt 0032). From namco-ai-build-02 the slots follow Bally's release order
  so the ghosts leave in Pac-Man's order: Binky 0, Pippy 1, Dinky 2, Sly 3. A build's listing
  records its assignment (slots_for_build).
"""

from __future__ import annotations

import re
from pathlib import Path

import namco_reference as namco

NATIVE = {0x10: namco.RIGHT, 0x40: namco.DOWN, 0x20: namco.LEFT, 0x80: namco.UP}
BIT = {value: key for key, value in NATIVE.items()}
ROUTE_OFFSET = {0x80: 2, 0x40: 3, 0x10: 4, 0x20: 5}  # $BCBB
CORNER = {"blinky": (21, -3), "clyde": (0, 28), "pinky": (2, -3), "inky": (23, 28)}
PERSONALITY = {0: "blinky", 1: "clyde", 2: "pinky", 3: "inky"}            # Prompt 0032 slots
HOUSE_ORDER = {0: "blinky", 1: "pinky", 2: "inky", 3: "clyde"}           # Pac-Man release order
NAME = {"blinky": "Binky", "clyde": "Sly", "pinky": "Pippy", "inky": "Dinky"}
SCATTER = {g: CORNER[p] for g, p in PERSONALITY.items()}


def slots_for_build(build: Path) -> dict[int, str]:
    """Slot -> personality, from the G_SLY/G_PIP/G_DIN symbols in the build's own listing.
    Listings without them (namco-ai-build-01) use the Prompt 0032 slots."""
    listing = build / "namco_ai.lst"
    found = {}
    if listing.exists():
        for symbol, value in re.findall(r"\b(G_SLY|G_PIP|G_DIN)\s+equ\s+(\d+)", listing.read_text()):
            found[{"G_SLY": "clyde", "G_PIP": "pinky", "G_DIN": "inky"}[symbol]] = int(value)
    if not found:
        return dict(PERSONALITY)
    slots = {0: "blinky"} | {slot: personality for personality, slot in found.items()}
    if sorted(slots) != [0, 1, 2, 3]:
        raise ValueError(f"{listing}: incomplete slot assignment {slots}")
    return slots
LIMITS = {1: [7, 27, 34, 54, 59, 79, 84], 2: [7, 27, 34, 54, 59], 5: [5, 25, 30, 50, 55]}


def tile(native_y: int, native_x: int) -> tuple[int, int]:
    return (184 - native_y) >> 3, (native_x - 24) >> 3


def encode(col: int, row: int) -> tuple[int, int]:
    return (row + 0x40) & 0xFF, (0x40 - col) & 0xFF


def decode(pair: tuple[int, int]) -> tuple[int, int]:
    def signed(value: int) -> int:
        return value - 256 if value >= 128 else value
    return 0x40 - pair[1] if pair[1] < 0xC0 else 0x40 - (pair[1] - 256), signed((pair[0] - 0x40) & 0xFF)


def targets(ram: bytes, chase: bool, slots: dict[int, str] | None = None) -> dict[int, tuple[int, int]]:
    """(col, row) per ghost slot from a RAM image of $6000 upward."""
    slots = slots or PERSONALITY
    clyde = next(g for g, p in slots.items() if p == "clyde")
    player = encode(*tile(ram[0x06], ram[0x07]))
    vector = namco.VECTORS.get(NATIVE.get(ram[0x04], -1), (0, 0))
    binky = encode(*tile(ram[0x17], ram[0x18]))
    sly = encode(*tile(ram[0x17 + 4 * clyde], ram[0x18 + 4 * clyde]))
    found = namco.targets(player, vector, binky, sly, chase)
    result = {g: decode(found[slots[g]]) for g in range(4)}
    for g in range(4):
        scatter = not chase or (g == clyde and namco.distance(player, sly) < namco.CLYDE_NEAR)
        if scatter:
            result[g] = CORNER[slots[g]]
    return result


def decide(record: bytes, group: int, ghost_y: int, ghost_x: int, current: int,
           target: tuple[int, int]) -> tuple[int, int]:
    """(next node, native direction) at a corridor end, from the ten-byte record."""
    here = tile(ghost_y, ghost_x)
    open_ways = {NATIVE[bit] for bit, offset in ROUTE_OFFSET.items() if record[offset + group]}

    def open_(candidate):
        step = (candidate[0] - encode(*here)[0], candidate[1] - encode(*here)[1])
        return any(namco.VECTORS[d] == (step[0] & 0xFF, step[1] & 0xFF) for d in open_ways)

    now = NATIVE.get(current, namco.RIGHT)
    choice = namco.choose(encode(*here), encode(*target), now, open_)
    if choice not in open_ways or choice == now ^ 2:
        choice = now ^ 2  # dead end: only the way back
        if choice not in open_ways:
            return 0, BIT[now]
    bit = BIT[choice]
    return record[ROUTE_OFFSET[bit] + group], bit


def limit_frames(level: int) -> list[int]:
    seconds = LIMITS[1] if level <= 1 else LIMITS[2] if level <= 4 else LIMITS[5]
    return [s * 60 for s in seconds]
