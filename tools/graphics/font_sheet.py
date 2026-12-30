#!/usr/bin/env python3
"""Baby Pac-Man's text font as an editable PNG sheet (Tighe, 2026-12-30).

    python3 tools/graphics/font_sheet.py export BUILD_DIR_OR_U12 SHEET.png [--preview ZOOM.png]
    python3 tools/graphics/font_sheet.py check SHEET.png

Tighe: "give me a file of the font exported from Pac-Man so I can edit it ... We will use my
PNG file as the source going forward so we don't need the ROMs for the fonts."

The sheet holds the 39 cells of the font table at $F252-$F4C1 in U12 (0-9, A-Z, blank, &, .),
each as the upright 8 wide x 16 tall cell seen on the portrait screen. Cells sit on a grid of
13 per row with a 1-pixel grey border around each:

    row 0: 0-9          row 1: A-M          row 2: N-Z          row 3: blank & .

Pixels inside a cell must be pure white (ink) or pure black (paper). The grey border and the
unused slots are ignored. The sheet is 1 pixel per screen pixel; zoom in to edit it.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
import zipfile

from PIL import Image

CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ &."
GLYPHS = len(CHARS)                 # 39
WIDTH, HEIGHT = 8, 16               # one portrait cell
COLUMNS = 13
INK, PAPER, BORDER = (255, 255, 255), (0, 0, 0), (128, 128, 128)
U12 = "891-06-u12.764"
FONT = 0xF252 - 0xE000              # offset of the font table in U12


class SheetError(Exception):
    pass


def slot(index: int) -> tuple[int, int]:
    """Grid (column, row) of glyph `index`: digits, A-M, N-Z, then blank & ."""
    if index < 10:
        return index, 0
    if index < 36:
        return (index - 10) % 13, 1 + (index - 10) // 13
    return index - 36, 3


def origin(index: int) -> tuple[int, int]:
    column, row = slot(index)
    return 1 + column * (WIDTH + 1), 1 + row * (HEIGHT + 1)


SIZE = (1 + COLUMNS * (WIDTH + 1), 1 + 4 * (HEIGHT + 1))


def decode(table: bytes) -> list[list[list[int]]]:
    """Font table (39 x 16 bytes) -> cells as portrait rows of 8 pixels.

    Each 16-byte entry is two native 8x8 cells; native pixel (x, y) is portrait (7 - y, x)
    within its half (as in apply_namco_font.cell_bytes)."""
    if len(table) != GLYPHS * 16:
        raise SheetError(f"font table is {len(table)} bytes, not {GLYPHS * 16}")
    cells = []
    for g in range(GLYPHS):
        data = table[g * 16:g * 16 + 16]
        cells.append([[data[(r // 8) * 8 + 7 - c] >> (7 - r % 8) & 1 for c in range(WIDTH)]
                      for r in range(HEIGHT)])
    return cells


def encode(cells: list[list[list[int]]]) -> bytes:
    out = bytearray()
    for portrait in cells:
        for half in range(2):
            for y in range(8):
                out.append(sum(portrait[half * 8 + x][7 - y] << (7 - x) for x in range(8)))
    return bytes(out)


def write_sheet(path: Path, cells: list[list[list[int]]]) -> None:
    image = Image.new("RGB", SIZE, BORDER)
    for g, portrait in enumerate(cells):
        x0, y0 = origin(g)
        for r in range(HEIGHT):
            for c in range(WIDTH):
                image.putpixel((x0 + c, y0 + r), INK if portrait[r][c] else PAPER)
    image.save(path)


def read_sheet(path: Path) -> list[list[list[int]]]:
    image = Image.open(path).convert("RGB")
    if image.size != SIZE:
        raise SheetError(f"{path}: sheet is {image.size[0]}x{image.size[1]}, not {SIZE[0]}x{SIZE[1]}")
    cells, bad = [], []
    for g in range(GLYPHS):
        x0, y0 = origin(g)
        portrait = []
        for r in range(HEIGHT):
            row = []
            for c in range(WIDTH):
                pixel = image.getpixel((x0 + c, y0 + r))
                if pixel not in (INK, PAPER):
                    bad.append(f"'{CHARS[g]}' row {r} column {c} is {pixel}")
                row.append(1 if pixel == INK else 0)
            portrait.append(row)
        cells.append(portrait)
    if bad:
        raise SheetError(f"{path}: pixels that are neither pure white nor pure black: "
                         + "; ".join(bad[:8]) + (f" (and {len(bad) - 8} more)" if len(bad) > 8 else ""))
    return cells


def write_preview(path: Path, cells: list[list[list[int]]], zoom: int = 12) -> None:
    """A zoomed copy with a faint pixel grid, for looking at only (not a source)."""
    write_sheet(path, cells)
    small = Image.open(path).convert("RGB")
    big = small.resize((SIZE[0] * zoom, SIZE[1] * zoom), Image.NEAREST)
    for x in range(0, big.size[0], zoom):
        for y in range(big.size[1]):
            if big.getpixel((x, y)) != BORDER:
                big.putpixel((x, y), (60, 60, 60))
    for y in range(0, big.size[1], zoom):
        for x in range(big.size[0]):
            if big.getpixel((x, y)) != BORDER:
                big.putpixel((x, y), (60, 60, 60))
    big.save(path)


def u12_bytes(source: Path) -> bytes:
    """U12 from a ROM file, or from a build directory's roms/ or mame-roms/babypac.zip."""
    if source.is_file():
        return source.read_bytes()
    if (source / "roms" / U12).is_file():
        return (source / "roms" / U12).read_bytes()
    with zipfile.ZipFile(source / "mame-roms/babypac.zip") as z:
        return z.read(U12)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export", help="write the font of a U12 (or build) as a sheet")
    export.add_argument("source", type=Path)
    export.add_argument("sheet", type=Path)
    export.add_argument("--preview", type=Path)
    check = commands.add_parser("check", help="read a sheet and report problems")
    check.add_argument("sheet", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "export":
            rom = u12_bytes(args.source)
            if len(rom) != 0x2000:
                raise SheetError(f"{args.source}: U12 is {len(rom)} bytes, not 8192")
            table = rom[FONT:FONT + GLYPHS * 16]
            cells = decode(table)
            assert encode(cells) == table
            write_sheet(args.sheet, cells)
            if args.preview:
                write_preview(args.preview, cells)
            if encode(read_sheet(args.sheet)) != table:
                raise SheetError("the written sheet does not read back as the same font")
            print(f"wrote {args.sheet} ({SIZE[0]}x{SIZE[1]})")
        else:
            cells = read_sheet(args.sheet)
            print(f"{args.sheet}: {GLYPHS} glyphs OK")
    except (SheetError, OSError, KeyError, zipfile.BadZipFile) as error:
        parser.exit(2, f"font sheet error: {error}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
