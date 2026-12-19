#!/usr/bin/env python3
"""Prepare and check Tighe's "DX" title artwork (local working folder, never committed).

First run: captures the title screen's video memory in MAME from a known build (attract,
frame 1500), draws its bitmap as the installed portrait monitor shows it (192 x 256, no
sprites), and writes into artifacts/graphics/title-dx-artwork/:
  title_dx.png           BABY and PAC-MAN moved 18 pixels left, a starting "DX" after PAC-MAN
  title_dx_babyline.png  the logo where it is, a starting "DX" right of BABY at its height
  reference/title.png    the title untouched (the comparison base)
  tms9928a.gpl           the chip's 15 colors as a GIMP palette
  README.txt
It never overwrites an existing edit. Every run then checks both edit files against the
reference and draws previews (previews/*_3x.png): changed area, colors outside the palette,
and the chip's color rule (see README).
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "artifacts/graphics/title-dx-artwork"
BUILD = ROOT / "artifacts/semantic/experiments/directional-eyes-build-07_2026-12-18_2311"
FRAME = 1500
# MAME's TMS9928A palette, colors 0-15 (0 transparent: shown as the black backdrop).
PALETTE = [(0, 0, 0), (0, 0, 0), (33, 200, 66), (94, 220, 120), (84, 85, 237), (125, 118, 252),
           (212, 82, 77), (66, 235, 245), (252, 85, 84), (255, 121, 120), (212, 193, 84),
           (230, 206, 128), (33, 176, 59), (201, 91, 186), (204, 204, 204), (255, 255, 255)]
NAMES = ["transparent", "black", "medium green", "light green", "dark blue", "light blue", "dark red",
         "cyan", "medium red", "light red", "dark yellow", "light yellow", "dark green", "magenta",
         "gray", "white"]
LUA = """
local out = os.getenv("TITLE_OUT")
local m = manager.machine
local vram = m.devices[":crtc"].spaces["vram"]
local n = 0
_G.t = emu.add_machine_frame_notifier(function()
  n = n + 1
  if n == %d then
    local f = io.open(out, "wb"); local t = {}
    for a = 0, 0x3FFF do t[#t + 1] = string.char(vram:read_u8(a)) end
    f:write(table.concat(t)); f:close(); m:exit()
  end end)
""" % FRAME
README = """Baby Pac-Man DX title. Local only: never commit these images (they contain the original title art).

Edit in GIMP (load the palette tms9928a.gpl: Windows > Dockable Dialogs > Palettes, then import):
  title_dx.png           BABY and PAC-MAN moved 18 pixels left (PAC-MAN now columns 14-133),
                         an 8-pixel gap, then "DX" (columns 142-176, rows 114-132 like PAC-MAN).
                         Recommended: unmoved, only 40 pixels are free right of PAC-MAN, too few
                         for a gap and a full-height DX.
  title_dx_babyline.png  the logo where it is, "DX" right of BABY at BABY's height (rows 90-103)
Edit either or both; tell Andy which one you want. The "DX" is only a starting point: redraw it,
recolor it, move it. Anything you change in the picture becomes the patch, so you may also move
the logo yourself.

Rules (the hardware's, not a style choice):
  - The picture is 192 x 256, the screen as the installed monitor shows it. Sprites (the flying
    Baby below PAC-MAN, the ghosts) are not in it: keep rows 136-170 free, the flying Baby's path.
  - Only the 15 colors in tms9928a.gpl. Black is the background.
  - Color rule: the screen is cut into strips 1 pixel wide and 8 pixels tall (rows 0-7, 8-15,
    ...). Each strip can hold only 2 colors, black included. A one-color DX on black always
    passes; an outline in a second color must not share a strip with the letter color and black.
  - Keep a few pixels from the screen's left and right edges: a CRT may hide them.
  - The title's "Bally" changes color in the attract mode; that is not an edit.

Check and redraw previews:  make title-dx-artwork
  previews/<file>_3x.png        your picture at 3x
  previews/<file>_changes_3x.png  what differs from the original (white), color-rule faults (red)
The report lists the changed area, colors outside the palette and color-rule faults.
"""


def capture() -> bytes:
    with tempfile.TemporaryDirectory(prefix="title-dx-") as directory:
        work = Path(directory)
        (work / "c.lua").write_text(LUA)
        env = {k: v for k, v in os.environ.items() if k not in {"DISPLAY", "WAYLAND_DISPLAY"}}
        env.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", TITLE_OUT=str(work / "vram.bin"))
        subprocess.run(["mame", "babypac", "-rompath", str(BUILD / "mame-roms"), "-video", "none", "-sound", "none",
                        "-nothrottle", "-skip_gameinfo", "-homepath", str(work), "-cfg_directory", str(work),
                        "-nvram_directory", str(work / "nvram"), "-autoboot_script", str(work / "c.lua")],
                       cwd=work, env=env, check=True, capture_output=True, timeout=600)
        return (work / "vram.bin").read_bytes()


def bitmap(vram: bytes) -> Image.Image:
    """Graphics II: names $1800, patterns $2000, colors $0000. Native (x, y) -> portrait (191 - y, x)."""
    image = Image.new("RGB", (192, 256))
    px = image.load()
    for row in range(24):
        for col in range(32):
            name, bank = vram[0x1800 + row * 32 + col], row // 8
            for line in range(8):
                pattern = vram[0x2000 + bank * 0x800 + name * 8 + line]
                color = vram[bank * 0x800 + name * 8 + line]
                for bit in range(8):
                    ink = color >> 4 if pattern & (0x80 >> bit) else color & 15
                    px[191 - (row * 8 + line), col * 8 + bit] = PALETTE[ink]
    return image


def letters(image: Image.Image, left: int, top: int, height: int, color: tuple[int, int, int]) -> None:
    """A starting "DX" in the logo's block style: a solid D with a slot, an X of thick strokes."""
    px = image.load()
    dw = round(height * 16 / 19)
    for y in range(height):
        cut = max(0, 3 - y, y - (height - 4))  # rounded right side, top and bottom rows
        for x in range(dw - [0, 1, 2, 4][min(cut, 3)]):
            hole = 3 <= y <= height - 4 and dw // 2 - 1 <= x <= dw // 2
            if not hole:
                px[left + x, top + y] = color
    x0, xw = left + dw + 2, round(height * 17 / 19)
    stroke = max(3, round(height * 5 / 19))
    for y in range(height):
        a = round(y * (xw - stroke) / (height - 1))
        for x in set(range(a, a + stroke)) | set(range(xw - stroke - a, xw - a)):
            px[x0 + x, top + y] = color


def shifted(image: Image.Image, by: int) -> Image.Image:
    """BABY (rows 90-103) and PAC-MAN (rows 114-132) moved left."""
    result = image.copy()
    band = image.crop((0, 88, 192, 136))
    blank = Image.new("RGB", (192, 48))
    blank.paste(band.crop((by, 0, 192, 48)), (0, 0))
    result.paste(blank, (0, 88))
    return result


def check(path: Path, reference: Image.Image) -> dict:
    image = Image.open(path).convert("RGB")
    report = {"file": path.name, "problems": []}
    if image.size != (192, 256):
        report["problems"].append(f"is {image.size[0]}x{image.size[1]}, not 192x256")
        return report
    px, ref = image.load(), reference.load()
    index = {rgb: i for i, rgb in enumerate(PALETTE) if i != 0}
    changed = [(x, y) for y in range(256) for x in range(192) if px[x, y] != ref[x, y]]
    if changed:
        xs, ys = [c[0] for c in changed], [c[1] for c in changed]
        report["changed"] = {"pixels": len(changed), "columns": f"{min(xs)}-{max(xs)}", "rows": f"{min(ys)}-{max(ys)}"}
        if any(136 <= y <= 170 for y in ys):
            report["problems"].append("changes in rows 136-170, the flying Baby's path")
    bad_colors = sorted({px[x, y] for x, y in changed if px[x, y] not in index})
    if bad_colors:
        report["problems"].append(f"{len(bad_colors)} colors outside the palette, e.g. {bad_colors[:3]}")
    faults = []
    for x in range(192):
        for y0 in range(0, 256, 8):
            strip = {index.get(px[x, y], -1) for y in range(y0, y0 + 8)}
            if len(strip) > 2:
                faults.append((x, y0))
    if faults:
        report["problems"].append(f"color rule: {len(faults)} strips with more than 2 colors, first at column "
                                  f"{faults[0][0]} rows {faults[0][1]}-{faults[0][1] + 7}")
    used = sorted({NAMES[index[px[x, y]]] for x, y in changed if px[x, y] in index})
    report["colors_in_changes"] = used
    out = WORK / "previews"
    out.mkdir(exist_ok=True)
    image.resize((576, 768), Image.NEAREST).save(out / f"{path.stem}_3x.png")
    marks = Image.new("RGB", (192, 256))
    mp = marks.load()
    for x, y in changed:
        mp[x, y] = (255, 255, 255)
    for x, y0 in faults:
        for y in range(y0, y0 + 8):
            mp[x, y] = (255, 0, 0)
    Image.blend(reference, marks, 0.6).resize((576, 768), Image.NEAREST).save(out / f"{path.stem}_changes_3x.png")
    return report


def main() -> int:
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "reference").mkdir(exist_ok=True)
    ref_path = WORK / "reference" / "title.png"
    if not ref_path.exists():
        bitmap(capture()).save(ref_path)
    reference = Image.open(ref_path).convert("RGB")
    yellow = PALETTE[10]
    if not (WORK / "title_dx.png").exists():
        first = shifted(reference, 18)  # PAC-MAN 14-133, an 8-pixel gap, DX 142-176
        letters(first, 142, 114, 19, yellow)
        first.save(WORK / "title_dx.png")
    if not (WORK / "title_dx_babyline.png").exists():
        second = reference.copy()  # the logo where it is; DX at BABY's height, right of BABY
        letters(second, 128, 90, 14, yellow)
        second.save(WORK / "title_dx_babyline.png")
    (WORK / "tms9928a.gpl").write_text("GIMP Palette\nName: TMS9928A (MAME)\nColumns: 4\n#\n" + "".join(
        f"{r:3d} {g:3d} {b:3d}\t{i:X} {NAMES[i]}\n" for i, (r, g, b) in enumerate(PALETTE) if i))
    (WORK / "README.txt").write_text(README)
    reports = [check(WORK / name, reference) for name in ("title_dx.png", "title_dx_babyline.png")]
    for report in reports:
        print(report)
    print(f"\nWorking folder: {WORK}")
    return 0 if all(not r["problems"] for r in reports) else 1


if __name__ == "__main__":
    sys.exit(main())
