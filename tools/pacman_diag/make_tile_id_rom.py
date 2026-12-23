#!/usr/bin/env python3
"""Pac-Man diagnostic tile ROM: every tile shows its own code in hex (Tighe, 2026-12-23).

    python3 tools/pacman_diag/make_tile_id_rom.py [OUTPUT_DIR]

Swap it into 5E (one 4 KiB 2732, as on Midway boards) or 5E + 5H (two 2 KiB 2716s,
as on Namco boards) and run the original game. Each 8x8 background tile then shows the
two hex digits of the code the video hardware actually fetched, upright on the cabinet's
portrait monitor. Comparing what is shown with what the game should draw separates
faults in the tile-code path (wrong digits, e.g. every tile ending in 0) from faults in
the tile ROM or its row and half address lines (garbled digits) and from faults in the
video RAM address path (correct digits in the wrong places).

All art here is drawn in this file; no original graphics are used. Digits use pixel
value 3, which is visible in every color set the game draws (runtime observation in
MAME, pacman set). A value-1 dot marks each tile's bottom-right corner, so the tile grid
shows in the maze color too.
"""

from __future__ import annotations

from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys
import zlib

ROOT = Path(__file__).resolve().parents[2]
PARENT = ROOT / "artifacts/pacman-diag"
PREFIX = "tile-id-build-"

HEX = {  # 3x5, drawn here
    "0": ["###", "#.#", "#.#", "#.#", "###"], "1": [".#.", "##.", ".#.", ".#.", "###"],
    "2": ["###", "..#", "###", "#..", "###"], "3": ["###", "..#", ".##", "..#", "###"],
    "4": ["#.#", "#.#", "###", "..#", "..#"], "5": ["###", "#..", "###", "..#", "###"],
    "6": ["###", "#..", "###", "#.#", "###"], "7": ["###", "..#", ".#.", ".#.", ".#."],
    "8": ["###", "#.#", "###", "#.#", "###"], "9": ["###", "#.#", "###", "..#", "###"],
    "A": [".#.", "#.#", "###", "#.#", "#.#"], "B": ["##.", "#.#", "##.", "#.#", "##."],
    "C": [".##", "#..", "#..", "#..", ".##"], "D": ["##.", "#.#", "#.#", "#.#", "##."],
    "E": ["###", "#..", "##.", "#..", "###"], "F": ["###", "#..", "##.", "#..", "#.."],
}


def upright(code: int) -> list[list[int]]:
    """The tile as seen on the cabinet: 8x8 pixel values, rows top to bottom."""
    tile = [[0] * 8 for _ in range(8)]
    for d, ch in enumerate(f"{code:02X}"):
        for y, row in enumerate(HEX[ch]):
            for x, c in enumerate(row):
                if c == "#":
                    tile[1 + y][d * 4 + x] = 3
    tile[7][7] = 1
    return tile


def encode(tile: list[list[int]]) -> bytes:
    """Upright tile -> 16 tile-ROM bytes.

    The monitor is mounted rotated: upright pixel (x, y) is native pixel (y, 7 - x).
    Native pixel (x, y) is in byte (8 if x < 4 else 0) + y; its high plane is bit 7 - x % 4,
    its low plane bit 3 - x % 4 (the decoder in tools/graphics/extract_ghost_graphics.py)."""
    out = bytearray(16)
    for uy in range(8):
        for ux in range(8):
            value = tile[uy][ux]
            nx, ny = uy, 7 - ux
            index, bit = (8 if nx < 4 else 0) + ny, 7 - nx % 4
            out[index] |= (value >> 1 & 1) << bit | (value & 1) << (bit - 4)
    return bytes(out)


def rom() -> bytes:
    return b"".join(encode(upright(code)) for code in range(256))


def main() -> int:
    data = rom()
    now = datetime.now().astimezone()
    parent = Path(sys.argv[1]) if len(sys.argv) > 1 else PARENT
    parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(data).hexdigest()
    for old in sorted(parent.glob(PREFIX + "*")):
        if (old / "manifest.json").exists() and json.loads((old / "manifest.json").read_text())["sha256"] == digest:
            print(f"unchanged: {old}")
            return 0
    numbers = [int(p.name[len(PREFIX):len(PREFIX) + 2]) for p in parent.glob(PREFIX + "*")]
    out = parent / f"{PREFIX}{max([0] + numbers) + 1:02d}_{now.strftime('%Y-%m-%d_%H%M')}"
    out.mkdir()
    files = {"pacman.5e (4 KiB, 2732)": ("pacman.5e", data),
             "5e (2 KiB, 2716, Namco boards)": ("tile-id.5e.2716", data[:0x800]),
             "5h (2 KiB, 2716, Namco boards)": ("tile-id.5h.2716", data[0x800:])}
    manifest = {"build": out.name, "built_at": now.isoformat(timespec="seconds"), "sha256": digest, "files": {}}
    for label, (name, blob) in files.items():
        (out / name).write_bytes(blob)
        manifest["files"][name] = {"use": label, "sha256": hashlib.sha256(blob).hexdigest(),
                                   "crc32": f"{zlib.crc32(blob):08x}", "sum16": f"{sum(blob) & 0xFFFF:04X}"}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
