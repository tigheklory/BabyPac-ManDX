"""Reference model of Namco Pac-Man ghost targeting and direction choice (Prompt 0032).

Follows the original Pac-Man (puckman) Z80 program instruction by instruction:

- $2966-$29E9  choose the direction to take at a tile
- $29EA/$2A12  squared distance: unsigned per-byte differences, 8-bit squares, 16-bit sum
- $2730        Blinky: player tile; scatter $221D unless the Elroy flag $4DB6 is set
- $276C        Pinky: player tile + 4 x direction vector, as one 16-bit addition
- $27A9        Inky: (player tile + 2 x vector) doubled, minus Blinky, byte by byte
- $27F1        Clyde: player tile, or scatter $3B40 when nearer than 8 tiles (64)
- $32FF        direction vectors, right, down, left, up

A tile is a (row, column) byte pair: row increases downward, column increases to the left.
In memory it is little-endian, row first, so it reads as the 16-bit value column * 256 + row.
"""

from __future__ import annotations

RIGHT, DOWN, LEFT, UP = 0, 1, 2, 3
VECTORS = {RIGHT: (0x00, 0xFF), DOWN: (0x01, 0x00), LEFT: (0x00, 0x01), UP: (0xFF, 0x00)}  # $32FF (row, column)
SCATTER = {"blinky": (0x1D, 0x22), "pinky": (0x1D, 0x39), "inky": (0x40, 0x20), "clyde": (0x40, 0x3B)}
CLYDE_NEAR = 0x40


def word(tile: tuple[int, int]) -> int:
    return tile[1] << 8 | tile[0]


def pair(value: int) -> tuple[int, int]:
    return value & 0xFF, value >> 8 & 0xFF


def add(tile: tuple[int, int], vector: tuple[int, int]) -> tuple[int, int]:
    """$2000: byte-wise addition without carry between bytes."""
    return (tile[0] + vector[0]) & 0xFF, (tile[1] + vector[1]) & 0xFF


def distance(a: tuple[int, int], b: tuple[int, int]) -> int:
    """$29EA: |row difference|^2 + |column difference|^2, kept to 16 bits."""
    return (abs(a[0] - b[0]) ** 2 + abs(a[1] - b[1]) ** 2) & 0xFFFF


def choose(tile: tuple[int, int], target: tuple[int, int], current: int, open_) -> int:
    """$2966: try right, down, left, up; skip the reverse and walls; ties go to the later one.

    ``open_(tile)`` says whether a ghost may enter that tile. With no candidate the current
    direction is kept, as the original does.
    """
    best, chosen = 0xFFFF, current
    for direction in (RIGHT, DOWN, LEFT, UP):
        if direction == current ^ 2:
            continue
        candidate = add(tile, VECTORS[direction])
        if not open_(candidate):
            continue
        value = distance(target, candidate)
        if value <= best:  # SBC HL,DE then JP C: equal distances replace the earlier choice
            best, chosen = value, direction
    return chosen


def ahead(player: tuple[int, int], vector: tuple[int, int], times: int) -> tuple[int, int]:
    """Player tile plus a multiple of its vector, as one 16-bit addition ($276C, $27A9)."""
    return pair(word(player) + times * word(vector))


def targets(player, vector, blinky, clyde, chase: bool, elroy: bool = False) -> dict[str, tuple[int, int]]:
    """Each ghost's target tile. ``chase`` is $4DC1 bit 0 during play."""
    two = ahead(player, vector, 2)
    inky = ((two[0] * 2 - blinky[0]) & 0xFF, (two[1] * 2 - blinky[1]) & 0xFF)
    near = distance(player, clyde) < CLYDE_NEAR
    return {"blinky": player if chase or elroy else SCATTER["blinky"],
            "pinky": ahead(player, vector, 4) if chase else SCATTER["pinky"],
            "inky": inky if chase else SCATTER["inky"],
            "clyde": SCATTER["clyde"] if not chase or near else player}


def in_tunnel(tile: tuple[int, int]) -> bool:
    """$1ED0: no decision while the column is below $21 or at least $3B (the side tunnels)."""
    return tile[1] < 0x21 or tile[1] >= 0x3B


NO_TURN_COLOR = 0x1A  # $1C0B: no decision when leaving a tile with this color attribute


def step(previous_tile, previous_tile_color: int, tile, travelling: int, pending: int, reverse: bool,
         target, open_) -> int:
    """The next direction stored on reaching a tile center ($1BD8-$1C33 for Blinky).

    ``previous_tile`` is the tile being left, ``tile`` the tile now ahead (already advanced),
    ``travelling`` the direction before this tile center ($4D28) and ``pending`` the stored
    next direction ($4D2C), which the ghost now takes.

    - A pending reversal ($4DB1-$4DB4, set at every scatter/chase change) wins: $1EFE stores
      the opposite of the travelling direction.
    - The tunnel ($1ED0) and no-turn ($1C0B) tests read the tile being left, before $1C27
      advances it, and keep the stored direction.
    - Otherwise $2966 chooses at the tile ahead, with the pending direction as current.
    """
    if reverse:
        return travelling ^ 2
    if previous_tile_color == NO_TURN_COLOR or in_tunnel(previous_tile):
        return pending
    return choose(tile, target, pending, open_)
