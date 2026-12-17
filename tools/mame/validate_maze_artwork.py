#!/usr/bin/env python3
"""Check a maze-artwork build in MAME against Tighe's drawing and its base build.

1. Video memory and screen pixels on all 16 levels, plus closed and earned states.
   Levels with authored art are compared with the artwork itself, not with the builder.
2. The recorded 0026 game: RAM, sprites, colors, sound, messages and NVRAM must match the base.
Captures are temporary; the report and screenshots go to ignored artifacts."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image

import validate_0026 as replay
import validate_0031 as mazes

sys.path.insert(0, str(replay.ROOT / "tools/graphics"))
import baby_maze  # noqa: E402
import build_maze_artwork as builder  # noqa: E402
import extract_maze_graphics as export  # noqa: E402

ROOT, require = replay.ROOT, replay.require
BUILDS = ROOT / "artifacts/semantic/experiments"
STACK = 0x380  # $6380-$63FF, as in Prompt 0030.


def capture(roms: Path, level: int, state: str, work: Path) -> Path:
    folder = work / f"{level}-{state}"
    folder.mkdir(parents=True)
    settings = {"closed": {"BPDX_CLOSED": "1"}, "earned": {"BPDX_EARNED": "1"}}.get(state, {})
    environment = {key: value for key, value in os.environ.items() if key not in {"DISPLAY", "WAYLAND_DISPLAY"}}
    environment.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", BPDX_CAPTURE_DIR=str(folder),
                       BPDX_LEVEL=str(level), **settings)
    subprocess.run(["mame", "babypac", "-rompath", str(roms), "-homepath", str(folder), "-cfg_directory", str(folder),
                    "-nvram_directory", str(folder / "nvram"), "-video", "none", "-sound", "none", "-nothrottle",
                    "-skip_gameinfo", "-seconds_to_run", "400", "-autoboot_script",
                    str(ROOT / "tools/mame/bpdx0031_maze_vram.lua")],
                   cwd=folder, env=environment, check=True, capture_output=True, timeout=600)
    return folder / (f"level-{level:02d}" + (f"-{state}" if state else ""))


def portrait(stem: Path) -> Image.Image:
    """The 192x224 maze area of the installed display."""
    with Image.open(stem.with_suffix(".png")) as image:
        return image.convert("RGB").crop((12, export.TOP + 12, 12 + export.WIDTH, export.TOP + 12 + export.HEIGHT))


def expected_screen(spec: dict, rom: bytes, art: export.BabyArt, level: int, state: str) -> dict:
    """Portrait pixel -> color index, straight from the artwork. Closed and earned parts included."""
    key = str((level - 1) % 3 + 1)
    item = spec["mazes"][key]
    raw = (ROOT / item["artwork"]).read_bytes()
    walls, bars = builder.maze_inputs(spec, rom, key, raw)
    original = baby_maze.palette(rom, level)
    pixels = {}
    scheme = item.get("colors")
    if scheme:
        # Art color says outer (slot 1) or inner (original slot 2 or 3); no painted doors.
        rgb = {code: art.rgb[code][:3] for code in range(2, 16)}
        nearest = {c: min(rgb, key=lambda k: sum((a - b) ** 2 for a, b in zip(rgb[k], c))) for c in set(walls.values())}
        outer_art = builder.number(scheme["outer_art"])
        keep = scheme.get("keep_original_level_colors")
        wall = original[1] >> 4 if keep else builder.number(scheme["outer"])
        door, inner, outer_points = set(), set(), set()
        for point, color in walls.items():
            if nearest[color] == outer_art:
                outer_points.add(point)
                pixels[point] = wall
            else:
                inner.add(point)
                slot = art.maze.codes[47 - point[0] // 4, point[1] // 8 + baby_maze.FIRST_COLUMN]
                pixels[point] = original[slot] >> 4 if keep else builder.number(scheme["inner"])
    else:
        door = {p for p, rgb in walls.items() if rgb[0] > 200}
        wall, dots = builder.number(spec["wall_color"]), builder.number(spec["door_color"])
        inner = set(walls) - builder.outer_walls(set(walls), door)
        for point in walls:
            pixels[point] = dots if point in door else wall
    for point in inner:
        slot = art.maze.codes[47 - point[0] // 4, point[1] // 8 + baby_maze.FIRST_COLUMN]
        if original[slot] == 0x11:
            pixels[point] = 1  # The original hides this area on this level.
    if state == "closed":
        pixels.update({point: wall for point in bars})
    else:
        for side in art.doors.values():
            for offset in side:
                y, column = (offset >> 8) * 8 + (offset & 7), offset & 0xF8
                for bit in range(8):
                    pixels.pop(export.portrait_point(column + bit, y), None)
    return pixels


def dot_color(spec: dict, level: int, rom: bytes) -> int:
    item = spec["mazes"][str((level - 1) % 3 + 1)]
    if item.get("colors", {}).get("keep_original_level_colors"):
        return baby_maze.palette(rom, level)[0] >> 4
    return builder.number(item["colors"]["dots"] if "colors" in item else spec["door_color"])


def pellet_color(spec: dict, art: export.BabyArt, level: int, px: int, py: int, original_rgb) -> int:
    """A pellet pixel's color. One original maze 2 pellet has two pixels in its area's wall slot
    (0031); with a color scheme they take that slot's new color, as the hardware draws them."""
    item = spec["mazes"][str((level - 1) % 3 + 1)]
    if "colors" not in item or original_rgb == art.rgb[art.slots[0] >> 4][:3]:
        return dot_color(spec, level, art.rom)
    slot = art.maze.codes[47 - px // 4, py // 8 + baby_maze.FIRST_COLUMN]
    if slot == 0:
        return dot_color(spec, level, art.rom)
    if item["colors"].get("keep_original_level_colors"):
        return (baby_maze.palette(art.rom, level)[slot] >> 4) or 1
    if slot == 1:
        return builder.number(item["colors"]["outer"])
    return 1 if baby_maze.palette(art.rom, level)[slot] == 0x11 else builder.number(item["colors"]["inner"])


def check_art(spec: dict, rom: bytes, level: int, state: str, stem: Path) -> dict:
    art = export.BabyArt(rom, json.loads(export.SPEC.read_text()), (level - 1) % 3 + 1, level)
    want = expected_screen(spec, rom, art, level, state)
    layers = art.layers()
    vram, screen = stem.with_suffix(".vram").read_bytes(), portrait(stem)
    sprites = [tuple(vram[0x1B00 + slot * 4:0x1B04 + slot * 4]) for slot in range(8)]
    hidden = {(x + dx, y + 1 + dy) for y, x, _, _ in sprites for dx in range(16) for dy in range(16)}
    compared = different = eaten = 0
    for py in range(export.HEIGHT):
        for px in range(export.WIDTH):
            x, y = py + export.TOP, 191 - px
            if baby_maze.pattern_offset(x, y) in mazes.LIVES:
                continue
            color = art.rgb[want[px, py]][:3] if (px, py) in want else (0, 0, 0)
            for name in ("pellets",) + (("energizers",) if state == "earned" else ()):
                if layers[name].getpixel((px, py))[3]:
                    color = layers[name].getpixel((px, py))[:3]
                    if name == "pellets":  # Dots share slot 0 with the doors.
                        color = art.rgb[pellet_color(spec, art, level, px, py, color)][:3]
            # Video memory, including pixels under sprites.
            offset = baby_maze.pattern_offset(x, y)
            pair = vram[offset]
            lit = vram[0x2000 + offset] >> (7 - (x & 7)) & 1
            shown = art.rgb[(pair >> 4 if lit else pair & 15) or 1][:3]
            if shown != color and layers["pellets"].getpixel((px, py))[3] and state == "earned" and shown == (0, 0, 0):
                eaten += 1  # Play has run for 40 frames, so a pellet may be gone.
                continue
            compared += 1
            different += shown != color
            if (x, y) not in hidden:
                different += screen.getpixel((px, py)) != color
    return {"pixels_compared_with_artwork": compared, "different": different, **({"pellet_pixels_eaten": eaten} if eaten else {})}


def check_replay(base: Path, roms: Path, work: Path) -> dict:
    inputs = replay.REPORT / "inputs.txt"
    before, after = (replay.capture(name, path, work, inputs) for name, path in (("before", base), ("after", roms)))
    result = {name: replay.digest(before / name) == replay.digest(after / name)
              for name in ("sat_color_writes.csv", "pia.bin", "audio.wav")}
    # The stack briefly holds the color and bitmap bytes being drawn, so it is listed, not required.
    left, right = ((item / "states.bin").read_bytes() for item in (before, after))
    moved = {index % replay.STATE for index in range(len(left)) if left[index] != right[index]}
    result["game RAM $6000-$637F and sprites"] = not moved - set(range(STACK, replay.RAM))
    result["nvram"] = replay.nvram(before) == replay.nvram(after)
    data = (after / "states.bin").read_bytes()
    play = [frame for frame in range(1000, replay.FRAMES) if data[frame * replay.STATE + 0x2A] & 0x40]
    return {"frames": replay.FRAMES, "maze_frames": len(play),
            "levels": sorted({data[frame * replay.STATE + 0x39] for frame in play}), "identical": result,
            "stack_bytes_that_differ": [f"0x{0x6000 + offset:04X}" for offset in sorted(moved) if offset < replay.RAM]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("build", nargs="?", type=Path, help="build directory; the newest one by default")
    parser.add_argument("--spec", type=Path, default=builder.SPEC, help="maze spec the build was made from")
    args = parser.parse_args()
    spec = json.loads(args.spec.read_text())
    folder = (args.build or builder.artwork.numbered_builds(BUILDS, spec["build_prefix"])[-1][1]).resolve()
    roms, base = folder / "mame-roms", ROOT / spec["base_build"] / "mame-roms"
    report_dir = ROOT / "artifacts/analysis" / folder.name
    report_dir.mkdir(parents=True, exist_ok=True)
    rom = export.load_rom(json.loads(export.SPEC.read_text()), ROOT / "roms/babypac.zip")
    report: dict = {"build": folder.name, "levels": {}}
    with tempfile.TemporaryDirectory(prefix="bpdx-maze-") as directory:
        work = Path(directory)
        for level in range(1, 17):
            maze = (level - 1) % 3 + 1
            for state in ("", "closed", "earned") if level <= 3 else ("",):
                stem = capture(roms, level, state, work / "new")
                if str(maze) in spec["mazes"]:
                    result = check_art(spec, rom, level, state, stem)
                    portrait(stem).resize((768, 896), Image.Resampling.NEAREST).save(report_dir / f"{stem.name}.png")
                else:
                    old = capture(base, level, state, work / "old")
                    one, two = (item.with_suffix(".vram").read_bytes() for item in (old, stem))
                    result = {"other_maze_vram_bytes_different": sum(a != b for a, b in zip(one, two))}
                report["levels"][f"level {level} {state}".strip()] = result
                print(f"level {level} {state}", result, flush=True)
        report["replay"] = check_replay(base, roms, work)
    print(json.dumps(report["replay"], indent=2))
    (report_dir / "validation.json").write_text(json.dumps(report, indent=2) + "\n")
    for name, item in report["levels"].items():
        require(not item.get("different") and not item.get("other_maze_vram_bytes_different"), f"{name} differs")
    require(all(report["replay"]["identical"].values()), "the replayed game differs")


if __name__ == "__main__":
    main()
