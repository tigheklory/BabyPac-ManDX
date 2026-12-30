#!/usr/bin/env python3
"""Namco 8x8 font in Baby Pac-Man's text, vertically centred (Tighe, 2026-12-22).

    python3 tools/graphics/apply_namco_font.py [--sheet SHEET.png] [--base BUILD_DIR]
    python3 tools/graphics/apply_namco_font.py --from-rom [PUCKMAN_ZIP] [--base BUILD_DIR]

Default (Tighe, 2026-12-30): the whole font table comes from Tighe's PNG font sheet
specs/graphics/dx_font.png (tools/graphics/font_sheet.py) and no Pac-Man ROM is read.
--from-rom is the original method below, kept for reference.

Tighe: "make a build using the namco font vertically centered". The Vidiot's only text
routine, $8CEF, draws each character from the font table at $F252-$F4C1 in U12: 39 glyphs
of 16 bytes (0-9, A-Z, blank, &, .), two native 8x8 bitmap cells that are one 8x16 cell on the
portrait screen (disassembly conclusion; $8D65 LDX #$F252 is the table's only reference).

Each Namco glyph (7x7, from the user's own Pac-Man tile ROM) is placed at columns 0-6, rows
4-10 of that cell. Pac-Man has no '&' or '.': the period is a 2x2 dot at the glyph's rows 5-6,
columns 2-3 (the same four pixels as Namco's period in Galaga, tile $2A), and the '&' is drawn
here in the same 2-pixel style. U12's compensation byte at $E000 is reset so the chip sums to
$FF, as the Vidiot's power-up test requires (docs/design/0019_SAT_ACCESSOR_RELOCATION.md).

The Namco glyphs are read at build time and never stored in the repository, so this builder
writes no patch: the build goes to the ignored experiments folder with a manifest of hashes,
and a row is added to BUILD_HISTORY.md.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parent))
import font_sheet  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
EXPERIMENTS = ROOT / "artifacts/semantic/experiments"
HISTORY = ROOT / "BUILD_HISTORY.md"
BASE = EXPERIMENTS / "dx-build-14_2026-12-20_1450"
SHEET = ROOT / "specs/graphics/dx_font.png"      # Tighe's font (2026-12-30)
PREFIX = "dx-font-build-"
NOTE = "{base} with the Namco 8x8 font, vertically centred in the 8x16 text cells"
SHEET_NOTE = "{base} with Tighe's font sheet {sheet} (Namco-style font, his &)"

U12 = "891-06-u12.764"
FONT = 0xF252 - 0xE000          # offset of the font table in U12
GLYPHS = 39
TOP = 4                          # first cell row of the 7-row glyph
TILE_NAMES = (("pm1_chg1.5e", "pm1_chg2.5h"), ("pacman.5e",), ("5e",))
# SHA-256 of the 36 Namco tiles used (codes $30-$39, $41-$5A, 16 bytes each), as in puckman.
TILES_SHA256 = "9104f9359b9cf08f010407b412cc2e86de9cc48b4dd996834a2f01f0108ada20"

PERIOD = ["......."] * 5 + ["..##...", "..##..."]
AMPERSAND = ["..###..",
             ".##.##.",
             ".##.##.",
             "..###..",
             ".##.###",
             "##..##.",
             ".###.##"]


class FontError(Exception):
    pass


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def tile_codes() -> list[int]:
    return list(range(0x30, 0x3A)) + list(range(0x41, 0x5B))


def tile_rom(archive: Path) -> bytes:
    """The Pac-Man tile ROM (4 KiB) from a puckman, pacman or mspacman set."""
    with zipfile.ZipFile(archive) as z:
        names = {Path(n).name: n for n in z.namelist()}
        for group in TILE_NAMES:
            if all(name in names for name in group):
                data = b"".join(z.read(names[name]) for name in group)
                if len(data) >= 0x1000:
                    return data[:0x1000]
    raise FontError(f"{archive}: no Pac-Man tile ROM (pm1_chg1.5e + pm1_chg2.5h, pacman.5e or 5e)")


def namco_glyph(tiles: bytes, code: int) -> list[str]:
    """One 8x8 Pac-Man tile -> the 7x7 glyph as portrait rows ('#' = ink).

    Tiles are 2 bits per pixel in two 4-pixel strips and are stored for the native,
    rotated monitor; turning one 90 degrees clockwise gives the upright glyph, whose
    ink is in columns 1-7 and rows 0-6."""
    data = tiles[code * 16:code * 16 + 16]
    native = [[(data[(8, 0)[x // 4] + y] >> (7 - x % 4) & 1) | (data[(8, 0)[x // 4] + y] >> (3 - x % 4) & 1)
               for x in range(8)] for y in range(8)]
    upright = [[native[7 - x][y] for x in range(8)] for y in range(8)]  # 90 degrees clockwise
    if any(upright[7]) or any(row[0] for row in upright):
        raise FontError(f"tile ${code:02X} has ink outside the 7x7 glyph")
    return ["".join("#" if bit else "." for bit in row[1:]) for row in upright[:7]]


def cell_bytes(glyph: list[str]) -> bytes:
    """A 7x7 glyph at columns 0-6, rows TOP..TOP+6 of the 8x16 portrait cell -> 16 font bytes.

    The two native 8x8 cells come from turning the portrait cell 90 degrees back: native
    pixel (x, y) is portrait (7 - y, x)."""
    portrait = [[0] * 8 for _ in range(16)]
    for row, text in enumerate(glyph):
        for col, char in enumerate(text):
            portrait[TOP + row][col] = 1 if char == "#" else 0
    out = bytearray(16)
    for half in range(2):
        for y in range(8):
            out[half * 8 + y] = sum(portrait[half * 8 + x][7 - y] << (7 - x) for x in range(8))
    return bytes(out)


def font_table(tiles: bytes) -> bytes:
    used = b"".join(tiles[code * 16:code * 16 + 16] for code in tile_codes())
    if sha256(used) != TILES_SHA256:
        raise FontError("the Pac-Man tile ROM's letters and digits are not the expected Namco font")
    glyphs = [namco_glyph(tiles, code) for code in tile_codes()]
    glyphs += [["......."] * 7, AMPERSAND, PERIOD]
    assert len(glyphs) == GLYPHS
    return b"".join(cell_bytes(glyph) for glyph in glyphs)


def balance(rom: bytearray) -> None:
    """Reset the compensation byte at offset 0 so the 8 KiB chip sums to $FF."""
    rom[0] = (rom[0] + 0xFF - sum(rom)) & 0xFF
    assert sum(rom) & 0xFF == 0xFF


def next_build(parent: Path, now: datetime) -> Path:
    numbers = [int(m[1]) for p in parent.glob(PREFIX + "*")
               if (m := re.fullmatch(re.escape(PREFIX) + r"(\d+)_\d{4}-\d{2}-\d{2}_\d{4}", p.name))]
    return parent / f"{PREFIX}{max([0] + numbers) + 1:02d}_{now.strftime('%Y-%m-%d_%H%M')}"


def build(puckman: Path | None, base: Path, parent: Path = EXPERIMENTS, sheet: Path | None = None) -> dict:
    manifest = json.loads((ROOT / "patches" / base.name / "manifest.json").read_text())
    expected = {p["filename"]: p["patched_sha256"] for p in manifest["patched"]}
    base_zip = base / "mame-roms/babypac.zip"
    with zipfile.ZipFile(base_zip) as z:
        members = {Path(n).name: z.read(n) for n in z.namelist()}
    for name, digest in expected.items():
        if sha256(members[name]) != digest:
            raise FontError(f"{base_zip}: {name} is not {base.name}'s")
    original_u12 = members[U12]
    if sheet is not None:
        tiles = None
        table = font_sheet.encode(font_sheet.read_sheet(sheet))[:GLYPHS * 16]   # U12's 39; the extra 4 are code
    else:
        tiles = tile_rom(puckman)
        table = font_table(tiles)
    rom = bytearray(original_u12)
    rom[FONT:FONT + GLYPHS * 16] = table
    balance(rom)
    members[U12] = bytes(rom)
    changed = [FONT + i for i in range(GLYPHS * 16) if rom[FONT + i] != original_u12[FONT + i]]
    changed += [0] if rom[0] != original_u12[0] else []

    now = datetime.now().astimezone()
    for _, existing in sorted((p.name, p) for p in parent.glob(PREFIX + "*")):
        old = existing / "manifest.json"
        record = json.loads(old.read_text()) if old.exists() else {}
        if record.get("u12_sha256") == sha256(rom) and record.get("base_build") == base.name:
            return {"output_directory": str(existing), **record, "status": "unchanged"}
    output = next_build(parent, now)
    (output / "roms").mkdir(parents=True)
    (output / "mame-roms").mkdir()
    (output / "roms" / U12).write_bytes(rom)
    archive = output / "mame-roms/babypac.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(members):
            info = zipfile.ZipInfo(name, (1996, 12, 24, 23, 32, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, members[name])
    result = {
        "build": output.name,
        "built_at": now.isoformat(timespec="seconds"),
        "description": (SHEET_NOTE.format(base=base.name.split("_")[0], sheet=sheet.name) if sheet is not None
                        else NOTE.format(base=base.name.split("_")[0])),
        "base_build": base.name,
        "base_u12_sha256": sha256(original_u12),
        "u12_sha256": sha256(rom),
        "u12_crc32": f"{zlib.crc32(bytes(rom)):08x}",
        "u12_bytes_changed": len(changed),
        "u12_sum16": f"{sum(rom) & 0xFFFF:04X}",
        **({"font_sheet": sheet.name, "font_sheet_sha256": sha256(sheet.read_bytes())} if sheet is not None
           else {"input_tiles_sha256": sha256(tiles), "namco_glyphs_sha256": TILES_SHA256}),
        "mame_archive_sha256": sha256(archive.read_bytes()),
        "other_files": "unchanged from the base build",
        "font": ({"table": "$F252-$F4C1", "source": "font sheet, its first 39 cells"} if sheet is not None else
                 {"table": "$F252-$F4C1", "rows": f"{TOP}-{TOP + 6}", "columns": "0-6",
                  "authored": {"&": AMPERSAND, ".": PERIOD}}),
        "status": "created",
    }
    (output / "manifest.json").write_text(json.dumps(result, indent=2) + "\n")
    if parent == EXPERIMENTS:
        with HISTORY.open("a") as stream:
            stream.write(f"| {now.strftime('%Y-%m-%d %H:%M')} | `{output.name}` | {result['description']} | "
                         f"U12 `{result['u12_sha256']}` | `{result['mame_archive_sha256']}` | "
                         + (f"none yet: the font is from `{sheet.name}` |\n" if sheet is not None else
                            "none: the font is read from the user's Pac-Man ROM at build time |\n"))
    return {"output_directory": str(output), **result}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--from-rom", nargs="?", type=Path, const=ROOT / "roms/puckman.zip", metavar="PUCKMAN_ZIP",
                        help="read the glyphs from a Pac-Man tile ROM instead of the sheet")
    parser.add_argument("--base", type=Path, default=BASE)
    parser.add_argument("--sheet", type=Path, default=SHEET, help="PNG font sheet (default: %(default)s)")
    args = parser.parse_args()
    try:
        result = build(args.from_rom, args.base.resolve(), sheet=None if args.from_rom else args.sheet)
    except (FontError, font_sheet.SheetError, OSError, KeyError, zipfile.BadZipFile) as error:
        parser.exit(2, f"font error: {error}\n")
    print(json.dumps(result, indent=2))
    print(f'\nPlay:\nmame babypac -rompath "{result["output_directory"]}/mame-roms" -window -skip_gameinfo')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
