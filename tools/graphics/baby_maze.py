"""Decode Baby Pac-Man's mazes from the verified Vidiot ROM (Prompt 0031).

Repeats what the original drawing routines do, in native TMS9928A coordinates:
``x`` runs along a scanline (0-255) and ``y`` counts scanlines (0-191). On the
installed portrait monitor, native (x, y) is seen at (191 - y, x).
"""

from __future__ import annotations

from dataclasses import dataclass, field

BASE = 0x8000
MAZE_TABLE = 0x8028        # three word entries per field, one per maze
PALETTES = 0x9664          # four color bytes per level
FIRST_COLUMN = 4           # native cell columns 0-3 hold the score
COLOR_ROWS, HALF_ROWS = 14, 12
ROUTES = ((0x80, 0), (0x40, 1), (0x10, 2), (0x20, 3))  # direction bit, record offset
LAST_X_NODE, LAST_NODE = 0x2A, 0x56
FIELDS = {"navigation": 0x00, "patterns": 0x06, "colors": 0x0C, "pellets": 0x12, "ghost_start": 0x18,
          "fruit": 0x1E, "pellet_count": 0x24, "tunnel_bars": 0x2A, "player_node": 0x30}
ENERGIZERS = (0x1654, 0x16C4, 0x00C4, 0x0054)  # $BF18, color table addresses


def word(rom: bytes, address: int) -> int:
    return rom[address - BASE] << 8 | rom[address - BASE + 1]


@dataclass
class Maze:
    number: int
    pointer: int
    addresses: dict[str, int]
    codes: dict[tuple[int, int], int]          # (native y // 4, cell column) -> color slot 0-3
    patterns: bytearray                        # 6,144 bytes, VRAM $2000-$37FF, as stored (doors closed)
    pellets: list[tuple[int, int]]             # native (x, y) of each 2x2 pellet's first pixel
    pellet_count: int
    nodes: dict[int, tuple[int, int, int]]     # node -> (fixed coordinate, low, high)
    links: list[tuple[int, int, int, int]] = field(default_factory=list)


def pattern_offset(x: int, y: int) -> int:
    return (y >> 3) * 256 + (x & 0xF8) + (y & 7)


def pixel(patterns: bytes, x: int, y: int) -> int:
    return patterns[pattern_offset(x, y)] >> (7 - (x & 7)) & 1


def set_pixel(patterns: bytearray, x: int, y: int) -> None:
    patterns[pattern_offset(x, y)] |= 0x80 >> (x & 7)


def decode(rom: bytes, number: int) -> Maze:
    """Maze 1, 2 or 3, as drawn by $92D4-$93C6 and listed by the $8028 tables."""
    pointer = MAZE_TABLE + 2 * (number - 1)
    addresses = {name: word(rom, pointer + offset) for name, offset in FIELDS.items()
                 if name in ("navigation", "patterns", "colors", "pellets", "tunnel_bars")}
    addresses.update({name: pointer + offset for name, offset in FIELDS.items() if name not in addresses})

    # $930C: two bits per four scanlines; $92F8-$9350 repeats the half mirrored.
    codes = {}
    for row in range(HALF_ROWS):
        for byte in range(COLOR_ROWS):
            value = rom[addresses["colors"] - BASE + row * COLOR_ROWS + byte]
            for part in range(4):
                code = value >> (6 - 2 * part) & 3
                column = FIRST_COLUMN + byte * 2 + part // 2
                line = row * 2 + part % 2
                codes[line, column] = codes[47 - line, column] = code

    # $9368-$93C4: 12 cell rows of 224 bytes, then the same bytes mirrored.
    patterns = bytearray(0x1800)
    start = addresses["patterns"] - BASE
    for y in range(HALF_ROWS * 8):
        for column in range(FIRST_COLUMN, 32):
            value = rom[start + (y >> 3) * 224 + (column - FIRST_COLUMN) * 8 + (y & 7)]
            patterns[pattern_offset(column * 8, y)] = value
            patterns[pattern_offset(column * 8, 191 - y)] = value

    # $9505: four zero-terminated groups of (y, x). Each has a twin at $BE - y.
    pellets, cursor = [], addresses["pellets"]
    for _ in range(4):
        while rom[cursor - BASE]:
            y, x = rom[cursor - BASE], rom[cursor - BASE + 1]
            pellets += [(x, y), (x, 0xBE - y)]
            cursor += 2
        cursor += 2

    maze = Maze(number, pointer, addresses, codes, patterns, pellets,
                rom[addresses["pellet_count"] - BASE], {})
    _navigation(rom, maze)
    return maze


def _navigation(rom: bytes, maze: Maze) -> None:
    """Ten-byte records: low bound, high bound, four exits per end (Prompt 0012)."""
    base = maze.addresses["navigation"] - BASE
    bounds = {node: (rom[base + node * 10], rom[base + node * 10 + 1]) for node in range(LAST_NODE + 1)}
    fixed: dict[int, int] = {}
    for node, (low, high) in bounds.items():
        for end in (0, 1):
            for bit, offset in ROUTES:
                target = rom[base + node * 10 + 2 + end * 4 + offset]
                if target and target <= LAST_NODE:
                    maze.links.append((node, end, bit, target))
                    if (node <= LAST_X_NODE) != (target <= LAST_X_NODE):
                        fixed.setdefault(target, high if end else low)
    changed = True
    while changed:  # Straight continuations share the same fixed coordinate.
        changed = False
        for node, _, _, target in maze.links:
            if (node <= LAST_X_NODE) == (target <= LAST_X_NODE):
                for one, two in ((node, target), (target, node)):
                    if one in fixed and two not in fixed:
                        fixed[two] = fixed[one]
                        changed = True
    maze.nodes = {node: (fixed[node], *bounds[node]) for node in fixed}


def palette(rom: bytes, level: int) -> tuple[int, int, int, int]:
    """Color bytes for slots 0-3 on a level (1-16). Slot 0 is the pellet color."""
    at = PALETTES - BASE + (level - 1) * 4
    return rom[at + 2], rom[at + 3], rom[at], rom[at + 1]


def color_table(maze: Maze, colors: tuple[int, int, int, int], lit: bool = True) -> bytearray:
    """VRAM $0000-$17FF for the maze area, with all four energizers."""
    table = bytearray(0x1800)
    for (line, column), code in maze.codes.items():
        for y in range(line * 4, line * 4 + 4):
            table[pattern_offset(column * 8, y)] = colors[code]
    for address in ENERGIZERS:  # $BEE8: $1F shows the energizer, $11 hides it.
        for start in (address, address + 0xFC):
            for offset in range(4):
                table[start + offset] = 0x1F if lit else 0x11
    return table


def open_escape(patterns: bytearray, maze: Maze, right: bool) -> set[int]:
    """$97CA and $97CF clear 12 scanlines of one cell column. Returns the offsets."""
    cursor = (0x25EC if right else 0x31E8) - 0x2000 - (0x10 if maze.number == 1 else 0)
    cleared = set()
    for _ in range(12):
        patterns[cursor] = 0
        cleared.add(cursor)
        cursor += 1
        if not cursor & 7:
            cursor += 0xF8
    return cleared


def tunnel_bars(rom: bytes, maze: Maze) -> dict[int, int]:
    """$9786: bytes that close both side tunnels while $603B is zero."""
    result = {}
    cursor = maze.addresses["tunnel_bars"]
    for shift in (0, 0x12FC):
        address, at = (word(rom, cursor) + shift & 0x3FFF) - 0x2000, cursor + 2
        while rom[at - BASE] != 0x0F:
            result[address] = result[address + 1] = rom[at - BASE]
            address, at = address + 8, at + 1
    return result


def add_pellets(patterns: bytearray, maze: Maze) -> None:
    for x, y in maze.pellets:
        for dx in (0, 1):
            for dy in (0, 1):
                set_pixel(patterns, x + dx, y + dy)
