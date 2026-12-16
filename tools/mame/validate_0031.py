#!/usr/bin/env python3
"""Check the Prompt 0031 maze decoder and exports against the running games.

Baby Pac-Man: complete maze VRAM and screen pixels on all 16 levels, closed and earned
states, and corridor records against recorded character positions. Pac-Man and
Ms. Pac-Man: exported mazes against screen pixels. Captures are temporary."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image

import validate_0026 as replay

sys.path.insert(0, str(replay.ROOT / "tools/graphics"))
import baby_maze  # noqa: E402
import extract_maze_graphics as export  # noqa: E402

ROOT = replay.ROOT
REPORT = ROOT / "artifacts/analysis/0031-maze-graphics/validation.json"
LIVES = {row * 256 + 0xF8 + line for row in range(9, 15) for line in range(8)}  # HUD, not maze


def mame(game: str, script: str, work: Path, **settings: str) -> None:
    environment = {key: value for key, value in os.environ.items() if key not in {"DISPLAY", "WAYLAND_DISPLAY"}}
    environment.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", **settings)
    work.mkdir(parents=True, exist_ok=True)
    subprocess.run(["mame", game, "-rompath", str(ROOT / "roms"), "-homepath", str(work), "-cfg_directory", str(work),
                    "-nvram_directory", str(work / "nvram"), "-video", "none", "-sound", "none", "-nothrottle",
                    "-skip_gameinfo", "-seconds_to_run", "400", "-autoboot_script", str(ROOT / "tools/mame" / script)],
                   cwd=work, env=environment, check=True, capture_output=True, timeout=600)


def check_level(rom: bytes, spec: dict, level: int, work: Path, state: str) -> dict:
    settings = {"closed": {"BPDX_CLOSED": "1"}, "earned": {"BPDX_EARNED": "1"}}.get(state, {})
    mame("babypac", "bpdx0031_maze_vram.lua", work / f"{level}-{state}", BPDX_CAPTURE_DIR=str(work),
         BPDX_LEVEL=str(level), **settings)
    stem = work / (f"level-{level:02d}" + (f"-{state}" if state else ""))
    vram = stem.with_suffix(".vram").read_bytes()
    art = export.BabyArt(rom, spec, (level - 1) % 3 + 1, level)
    patterns, eaten = bytearray(art.maze.patterns), []
    if state == "closed":
        for offset, value in art.bars.items():
            patterns[offset] = value
    else:
        for right in (True, False):
            baby_maze.open_escape(patterns, art.maze, right)
    bare = bytes(patterns)
    baby_maze.add_pellets(patterns, art.maze)
    if state == "earned":  # Play has run for 40 frames, so the first pellets may be gone.
        for x, y in art.maze.pellets:
            corners = [(x + dx, y + dy) for dx in (0, 1) for dy in (0, 1)]
            if not any(baby_maze.pixel(vram[0x2000:0x3800], *point) for point in corners):
                eaten += corners
        for x, y in eaten:
            offset = baby_maze.pattern_offset(x, y)
            patterns[offset] &= ~(0x80 >> (x & 7)) | bare[offset]
    colors = baby_maze.color_table(art.maze, art.slots, lit=state == "earned")
    area = [offset for offset in range(0x1800) if offset & 0xFF >= 0x20 and offset not in LIVES]
    wrong = sum(patterns[offset] != vram[0x2000 + offset] or colors[offset] != vram[offset] for offset in area)
    names = all(vram[0x1800 + index] == index & 0xFF for index in range(768))
    registers = next(line for line in stem.with_suffix(".txt").read_text().splitlines() if line.startswith("registers"))

    layers = art.layers()
    parts = ["walls", "ghost-house", "escape-routes", "pellets"]
    parts += ["escape-doors", "side-tunnel-bars"] if state == "closed" else []
    parts += ["energizers"] if state == "earned" else []
    expected = export.stack(*[layers[name] for name in parts], background=export.BLACK)
    sprites = [tuple(vram[0x1B00 + slot * 4:0x1B04 + slot * 4]) for slot in range(8)]
    hidden = {(x + dx, y + 1 + dy) for y, x, _, _ in sprites for dx in range(16) for dy in range(16)}
    hidden |= set(eaten)
    compared = different = 0
    with Image.open(stem.with_suffix(".png")) as image:
        screen = image.convert("RGB")
    for py in range(export.HEIGHT):
        for px in range(export.WIDTH):
            x, y = py + export.TOP, 191 - px
            if (x, y) in hidden or baby_maze.pattern_offset(x, y) in LIVES:
                continue
            compared += 1
            different += screen.getpixel((px + 12, py + export.TOP + 12)) != expected.getpixel((px, py))[:3]
    return {"vram_bytes_compared": len(area) * 2, "vram_bytes_different": wrong, "name_table_is_identity": names,
            "registers": registers[10:], "pixels_compared": compared, "pixels_different": different,
            **({"pellets_already_eaten": len(eaten) // 4} if eaten else {})}


def check_navigation(rom: bytes, level: int, work: Path) -> dict:
    folder = work / f"play-{level}"
    mame("babypac", "bpdx0030_maze_sweep.lua", folder, BPDX_LEVEL=str(level), BPDX_CAPTURE_DIR=str(folder),
         BPDX_FRAMES="9000", BPDX_PLAYER=str(ROOT / "tools/mame/bpdx0026_ghost_colors.lua"))
    maze, data = baby_maze.decode(rom, level), (folder / "states.bin").read_bytes()
    pen_x = baby_maze.word(rom, maze.addresses["ghost_start"]) & 0xFF
    good = wrong = outside = 0
    for frame in range(1300, 9000):
        state = data[frame * replay.STATE:(frame + 1) * replay.STATE]
        if not state[0x2A] & 0x40 or not state[0x2B] & 0x80 or state[0x39] != level:
            continue
        for actor, start in enumerate((0x04, 0x15, 0x19, 0x1D, 0x21)):
            node, y, x = state[start + 1:start + 4]
            if actor and (state[0x12] & 0x11 << (actor - 1) or x == pen_x and 71 <= y <= 105) or node not in maze.nodes:
                outside += 1  # In the pen, returning, or on an escape route.
                continue
            fixed, low, high = maze.nodes[node]
            across, along = (y, x) if node <= baby_maze.LAST_X_NODE else (x, y)
            good, wrong = good + (across == fixed and low <= along <= high), wrong + (not (across == fixed and low <= along <= high))
    path = {(x, y) for x, y in export.BabyArt(rom, json.loads(export.SPEC.read_text()), level, level).corridor()}
    reached = sum(any((x + dx, y + dy) in path for dx in (0, 1) for dy in (0, 1)) for x, y in maze.pellets)
    return {"positions_on_decoded_corridors": good, "positions_off_corridors": wrong, "pen_or_escape_positions": outside,
            "pellets_on_corridors": reached, "pellets": len(maze.pellets)}


def check_pac(spec: dict, key: str, item: dict) -> dict:
    section = spec[key]
    stem = export.CAPTURES / f"{section['mame_set']}-level-{item['level']:02d}"
    with Image.open(stem.with_suffix(".png")) as image:
        screen = image.convert("RGB")
    sprites = stem.with_suffix(".sprites").read_bytes()
    hidden = {(239 - sprites[16 + slot * 2] + dx, 272 - sprites[17 + slot * 2] + dy)
              for slot in range(8) for dx in range(-1, 16) for dy in range(16)}
    with Image.open(export.OUTPUT / section["directory"] / section["maze_directory"] / f"{item['name']}_complete.png") as image:
        maze = image.convert("RGB")
    points = [(x, y) for y in range(248) for x in range(224) if (x, y + 24) not in hidden]
    return {"pixels_compared": len(points),
            "pixels_different": sum(maze.getpixel((x, y)) != screen.getpixel((x, y + 24)) for x, y in points)}


def main() -> None:
    spec = json.loads(export.SPEC.read_text())
    rom = export.load_rom(spec, ROOT / "roms/babypac.zip")
    report: dict = {"baby_pac_man": {}, "navigation": {}, "references": {}}
    with tempfile.TemporaryDirectory(prefix="bpdx0031-") as directory:
        work = Path(directory)
        for level in range(1, 17):
            report["baby_pac_man"][f"level {level}"] = check_level(rom, spec, level, work, "")
        for level in (1, 2, 3):
            for state in ("closed", "earned"):
                report["baby_pac_man"][f"level {level} {state}"] = check_level(rom, spec, level, work, state)
            report["navigation"][f"maze {level}"] = check_navigation(rom, level, work)
    for key in ("pac_man", "ms_pac_man"):
        for item in spec[key]["mazes"]:
            report["references"][f"{key} {item['name']}"] = check_pac(spec, key, item)
    REPORT.write_text(json.dumps(report, indent=2) + "\n")
    for group in report.values():
        for name, item in group.items():
            print(name, item)
            for field in ("vram_bytes_different", "pixels_different", "positions_off_corridors"):
                replay.require(not item.get(field), f"{name}: {field}")
            replay.require(item.get("pellets_on_corridors") == item.get("pellets"), f"{name}: pellets")


if __name__ == "__main__":
    main()
