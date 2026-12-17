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
- Identity: Binky = Blinky (record 0), Sly = Clyde (1), Pippy = Pinky (2), Dinky = Inky (3).
"""

from __future__ import annotations

import namco_reference as namco

NATIVE = {0x10: namco.RIGHT, 0x40: namco.DOWN, 0x20: namco.LEFT, 0x80: namco.UP}
BIT = {value: key for key, value in NATIVE.items()}
ROUTE_OFFSET = {0x80: 2, 0x40: 3, 0x10: 4, 0x20: 5}  # $BCBB
SCATTER = {0: (21, -3), 1: (0, 28), 2: (2, -3), 3: (23, 28)}
PERSONALITY = {0: "blinky", 1: "clyde", 2: "pinky", 3: "inky"}
LIMITS = {1: [7, 27, 34, 54, 59, 79, 84], 2: [7, 27, 34, 54, 59], 5: [5, 25, 30, 50, 55]}


def tile(native_y: int, native_x: int) -> tuple[int, int]:
    return (184 - native_y) >> 3, (native_x - 24) >> 3


def encode(col: int, row: int) -> tuple[int, int]:
    return (row + 0x40) & 0xFF, (0x40 - col) & 0xFF


def decode(pair: tuple[int, int]) -> tuple[int, int]:
    def signed(value: int) -> int:
        return value - 256 if value >= 128 else value
    return 0x40 - pair[1] if pair[1] < 0xC0 else 0x40 - (pair[1] - 256), signed((pair[0] - 0x40) & 0xFF)


def targets(ram: bytes, chase: bool) -> dict[int, tuple[int, int]]:
    """(col, row) per ghost from a RAM image of $6000 upward."""
    player = encode(*tile(ram[0x06], ram[0x07]))
    vector = namco.VECTORS.get(NATIVE.get(ram[0x04], -1), (0, 0))
    binky = encode(*tile(ram[0x17], ram[0x18]))
    sly = encode(*tile(ram[0x1B], ram[0x1C]))
    found = namco.targets(player, vector, binky, sly, chase)
    result = {g: decode(found[PERSONALITY[g]]) for g in range(4)}
    for g in range(4):
        scatter = not chase or (g == 1 and namco.distance(player, sly) < namco.CLYDE_NEAR)
        if scatter:
            result[g] = SCATTER[g]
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
