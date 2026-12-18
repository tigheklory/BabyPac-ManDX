#!/usr/bin/env python3
"""Draw all 64 sprite patterns of a build, with what uses each one.

The 2,048-byte table at ROM $F4C2 is copied to VRAM $3800 (64 patterns of 16x16). Each
pattern is drawn upright as on the installed portrait monitor, with its pattern number, the
static role from disassembly (docs/design/0030_DEDICATED_FRIGHTENED_GHOST_FRAMES.md) and,
if census files are given, what MAME actually displayed (tools/mame/sprite_census.lua).

Output (local, ROM-derived, never committed): artifacts/graphics/sprite-map/<build>/
  sprite_map.png  8x8 grid at 4x, color-coded by availability
  sprite_map.csv  one row per pattern
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import re
import sys

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
TABLE = 0xF4C2
DEFAULT_BUILD = "namco-ai-build-04_2026-12-17_1525"

# Static roles (disassembly conclusions, Prompts 0028 and 0030; slots $EC-$F8 as changed there).
def static_role(name: int) -> tuple[str, str]:
    """(role, group). group decides the map color."""
    if name in (0x0C, 0x2C):
        return "Baby Pac-Man; also title screens", "player"
    if name <= 0x3C:
        return "Baby Pac-Man", "player"
    if name <= 0x50:
        return "Baby Pac-Man death animation", "player"
    roles = {0x54: ("ghost body frame 1 (Tighe)", "ghost"), 0x58: ("ghost body frame 2 (Tighe)", "ghost"),
             0x5C: ("returning eyes", "ghost"),
             0x64: ("caught score 2000", "score"), 0x6C: ("caught score 4000", "score"),
             0x78: ("caught score 8000", "score"), 0x80: ("caught score 16K", "score"),
             0xEC: ("ROM holds new code (0030); VRAM slot never displayed", "free"),
             0xF0: ("ROM holds 0030 code/reserve; VRAM slot never displayed", "free"),
             0xF4: ("frightened frame 1 (Tighe)", "ghost"), 0xF8: ("frightened frame 2 (Tighe)", "ghost"),
             0xFC: ("title screens / initials (static); not seen in census", "title")}
    if name in roles:
        return roles[name]
    if name in (0x60, 0x68, 0x70, 0x74, 0x7C, 0x84, 0x88, 0x8C):
        return "fruit score", "score"
    if 0x90 <= name <= 0xCC:
        return "fruit (two patterns overlaid per fruit)", "fruit"
    if 0xD0 <= name <= 0xE8:
        return "title screens / initials entry", "title"
    return "unknown", "unknown"


COLORS = {"player": (70, 70, 120), "ghost": (130, 60, 60), "score": (110, 90, 40), "fruit": (50, 100, 60),
          "title": (40, 110, 130), "free": (40, 150, 40), "duplicate": (150, 110, 30), "unknown": (90, 90, 90)}
LEGEND = (("player", "Baby Pac-Man"), ("ghost", "ghosts"), ("score", "scores"), ("fruit", "fruit"),
          ("title", "attract/title/initials only: borrowable during play"),
          ("free", "never displayed: free VRAM slot"),
          ("duplicate", "byte-identical copy of an earlier pattern: free if the code is changed to use the first"))


def pattern_image(data: bytes) -> Image.Image:
    """16x16 TMS9928A pattern, native orientation, then turned to the portrait monitor."""
    image = Image.new("L", (16, 16))
    for y in range(16):
        row = data[y] << 8 | data[y + 16]
        for x in range(16):
            image.putpixel((x, y), 255 if row >> (15 - x) & 1 else 0)
    return image.transpose(Image.Transpose.ROTATE_270)


def read_census(paths: list[Path]) -> dict[int, dict[str, int]]:
    """pattern -> {mode: frames} summed over census files."""
    seen: dict[int, dict[str, int]] = {}
    for path in paths:
        for line in path.read_text().splitlines():
            match = re.match(r"seen ([0-9A-F]{2}) .*modes=(\S*)", line)
            if match:
                modes = seen.setdefault(int(match.group(1), 16), {})
                for part in filter(None, match.group(2).split(",")):
                    mode, count = part.split("=")
                    modes[mode] = modes.get(mode, 0) + int(count)
    return seen


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--build", default=DEFAULT_BUILD)
    parser.add_argument("--census", type=Path, nargs="*", default=[], help="sprite_census.lua output files")
    args = parser.parse_args()
    image_path = ROOT / "artifacts/semantic/experiments" / args.build / "video_8000.bin"
    if not image_path.exists():
        print(f"Missing {image_path}", file=sys.stderr)
        return 2
    rom = image_path.read_bytes()
    census = read_census(args.census)
    out = ROOT / "artifacts/graphics/sprite-map" / args.build
    out.mkdir(parents=True, exist_ok=True)

    cell_w, cell_h, scale = 150, 112, 4
    sheet = Image.new("RGB", (8 * cell_w + 16, 8 * cell_h + 16 + 24 * len(LEGEND)), (24, 24, 24))
    draw = ImageDraw.Draw(sheet)
    rows = []
    first_copy: dict[bytes, int] = {}
    for index in range(64):
        name = index * 4
        offset = TABLE - 0x8000 + name * 8
        data = rom[offset:offset + 32]
        role, group = static_role(name)
        if data in first_copy and group != "free":
            role, group = f"identical to ${first_copy[data]:02X}; {role}", "duplicate"
        first_copy.setdefault(data, name)
        modes = census.get(name, {})
        shown = sum(modes.values())
        left, top = 8 + (index % 8) * cell_w, 8 + (index // 8) * cell_h
        draw.rectangle((left, top, left + cell_w - 6, top + cell_h - 6), fill=COLORS[group])
        art = pattern_image(data).resize((16 * scale, 16 * scale), Image.Resampling.NEAREST)
        draw.rectangle((left + 4, top + 4, left + 4 + 16 * scale, top + 4 + 16 * scale), fill=(0, 0, 0))
        sheet.paste((255, 255, 255), (left + 4, top + 4), art)
        draw.text((left + 74, top + 6), f"${name:02X}", fill=(255, 255, 255))
        draw.text((left + 74, top + 20), f"ROM ${TABLE + name * 8:04X}", fill=(220, 220, 220))
        if args.census:
            draw.text((left + 74, top + 34), f"seen {shown}" if shown else "not seen", fill=(255, 255, 160))
        words, line, y = role.split(), "", top + 72
        for word in words:  # wrap the role under the art
            if len(line) + len(word) > 23:
                draw.text((left + 4, y), line, fill=(235, 235, 235)); y += 11; line = ""
            line = f"{line} {word}".strip()
        draw.text((left + 4, y), line, fill=(235, 235, 235))
        rows.append({"pattern": f"${name:02X}", "rom": f"${TABLE + name * 8:04X}", "group": group, "role": role,
                     "frames_displayed": shown if args.census else "",
                     "modes": " ".join(f"{k}={v}" for k, v in sorted(modes.items())), "bytes": data.hex()})
    top = 8 + 8 * cell_h + 4
    for group, text in LEGEND:
        draw.rectangle((8, top, 28, top + 16), fill=COLORS[group])
        draw.text((36, top + 3), text, fill=(235, 235, 235))
        top += 24
    sheet.save(out / "sprite_map.png")
    with (out / "sprite_map.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {out / 'sprite_map.png'} and sprite_map.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
