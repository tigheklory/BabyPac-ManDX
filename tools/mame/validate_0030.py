#!/usr/bin/env python3
"""Prove that dedicated frightened frames appear exactly when a ghost is frightened.

The recorded 0026 game is replayed on ghost-artwork-build-01 and on a frightened-ghost
build whose temporary test art differs clearly from the body art. Captures are temporary."""

from __future__ import annotations

import collections
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image

import validate_0026 as replay

sys.path.insert(0, str(replay.ROOT / "tools/graphics"))
import build_frightened_ghosts as builder  # noqa: E402

BASE = replay.ROOT / "artifacts/semantic/experiments/ghost-artwork-build-01/mame-roms"
REPORT = replay.ROOT / "artifacts/analysis/0030-frightened-ghosts"
QUEUE = range(0x1B0, 0x230)  # Messages waiting to go to the MPU board.
SETTLE = 10  # A sample can fall inside an interrupt; real differences last longer.
STACK = 0x380  # $6380-$63FF is stack and may hold different return addresses.
START = 500  # Earlier frames are the power-on memory test.
SWAP = {0x54: 0xF4, 0x58: 0xF8}


def test_art(folder: Path) -> None:
    folder.mkdir()
    for name, box in (("frightened_frame-1.png", (0, 0, 16, 8)), ("frightened_frame-2.png", (0, 8, 16, 16))):
        image = Image.new("RGBA", (16, 16))
        image.paste((255, 255, 255, 255), box)
        image.save(folder / name)


def compare(before: Path, after: Path) -> dict:
    require = replay.require
    left, right = (before / "states.bin").read_bytes(), (after / "states.bin").read_bytes()
    ram, seen, problems, others = collections.Counter(), collections.Counter(), [], set()
    running, swaps, places = collections.Counter(), set(), set()
    for frame in range(START, replay.FRAMES):
        at = frame * replay.STATE
        a, b = left[at:at + replay.STATE], right[at:at + replay.STATE]
        queued = [offset for offset in QUEUE if a[offset] != b[offset]]
        while queued:
            first = queued.pop(0)
            if first in places and (not queued or queued[0] != first + 1):
                continue  # The other half of a swap has since been overwritten by a new message.
            if not queued or queued[0] != first + 1 or a[first:first + 2] != b[first:first + 2][::-1]:
                problems.append(("message queue", frame + 1, first))
                break
            queued.pop(0)
            swaps.add((first, a[first], a[first + 1]))
            places |= {first, first + 1}
        for offset in range(STACK):
            if offset in QUEUE or a[offset] == b[offset]:
                running[offset] = 0
                continue
            running[offset] += 1
            ram[f"0x{0x6000 + offset:04X}"] = max(ram[f"0x{0x6000 + offset:04X}"], running[offset])
            if running[offset] == SETTLE:
                problems.append(("game RAM", frame + 1, offset))
        sat_a, sat_b = a[replay.RAM:], b[replay.RAM:]
        for index in range(replay.SAT):
            ghost = index // 4
            wanted = sat_a[index]
            if index % 4 == 2:
                if ghost >= 4:
                    others.add(wanted & 0xFC)
                elif wanted in SWAP:
                    color = sat_a[index + 1] & 15
                    frightened = color in (4, 14)
                    wanted = SWAP[wanted] if frightened else wanted
                    seen[(("frightened" if color == 4 else "flashing") if frightened else "normal") + f" ${wanted:02X}"] += 1
                elif wanted:
                    seen[f"unchanged ${wanted:02X}"] += 1
            if sat_b[index] != wanted:
                problems.append(("sprite byte", frame + 1, index, sat_a[index], sat_b[index]))
    def sound(folder: Path) -> bytes:
        data = (folder / "pia.bin").read_bytes()
        return bytes(data[at + 5] for at in range(0, len(data), 6) if data[at + 4] == 2)

    def color_writes(folder: Path) -> list:
        rows = (line.split(",") for line in (folder / "sat_color_writes.csv").read_text().splitlines()[1:])
        # $819F repeats one title color in an idle loop, so its count depends only on timing.
        rows = (row for row in rows if row[1] != "819F")
        return [(int(row[2], 16) & 0x7F, row[3]) for row in rows]

    result = {"frames": replay.FRAMES - START, "ghost_frames_by_state": dict(sorted(seen.items())),
              "longest_game_ram_difference_in_frames": dict(ram),
              "swapped_neighboring_messages": [f"queue 0x{0x6000 + at:04X}: {one:02X} {two:02X}"
                                               for at, one, two in sorted(swaps)],
              "sound_board_output_identical": sound(before) == sound(after),
              "sprite_color_writes_identical": color_writes(before) == color_writes(after),
              "nvram_identical": replay.nvram(before) == replay.nvram(after),
              "patterns_used_by_other_sprites": sorted(f"${item:02X}" for item in others),
              "problem_count": len(problems), "problems": problems[:20]}
    require(not others & {0xEC, 0xF0, 0xF4, 0xF8}, "another sprite displays a frightened slot")
    return result


def sweep(name: str, roms: Path, work: Path, frames: int, **settings: str) -> dict:
    """Run one unpaired game and check every frame against the color rule."""
    folder = work / name
    folder.mkdir()
    environment = {key: value for key, value in os.environ.items() if key not in {"DISPLAY", "WAYLAND_DISPLAY"}}
    environment.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", BPDX_CAPTURE_DIR=str(folder),
                       BPDX_FRAMES=str(frames), BPDX_PLAYER=str(replay.ROOT / "tools/mame/bpdx0026_ghost_colors.lua"),
                       **settings)
    result = subprocess.run(
        ["mame", "babypac", "-rompath", str(roms), "-homepath", str(folder), "-cfg_directory", str(folder / "cfg"),
         "-nvram_directory", str(folder / "nvram"), "-video", "none", "-sound", "none", "-nothrottle",
         "-skip_gameinfo", "-seconds_to_run", "900", "-autoboot_script",
         str(replay.ROOT / "tools/mame/bpdx0030_maze_sweep.lua")],
        cwd=folder, env=environment, capture_output=True, text=True, timeout=900)
    data = (folder / "states.bin").read_bytes()
    replay.require(not result.returncode and len(data) == frames * replay.STATE, f"{name} did not finish")
    seen, mazes, levels, players = collections.Counter(), set(), set(), set()
    for frame in range(START, frames):
        state = data[frame * replay.STATE:(frame + 1) * replay.STATE]
        sat = state[replay.RAM:]
        for slot in range(10):
            pattern, color = sat[slot * 4 + 2] & 0xFC, sat[slot * 4 + 3] & 15
            new = pattern in (0xF4, 0xF8)
            replay.require(pattern not in (0xEC, 0xF0) and not (new and slot > 3), f"{name}: slot misuse")
            if slot < 4 and (new or pattern in SWAP):
                replay.require(new == (color in (4, 14)), f"{name} frame {frame + 1}: art and color disagree")
                seen["frightened art" if new else "body art"] += 1
        if state[0x2A] & 0x40 and state[0x2B] & 0x80:
            mazes.add(state[0x3C:0x3E].hex())
            levels.add(state[0x39])
            players.add(1 + (state[0x2B] & 1))
    return {"frames": frames, **seen, "levels": sorted(levels), "maze_pointers": sorted(mazes), "players": sorted(players)}


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="bpdx0030-") as directory:
        work = Path(directory)
        spec = builder.load_spec()
        test_art(work / "art")
        built = builder.build(spec, work / "art", work / "build")
        inputs = replay.REPORT / "inputs.txt"
        before = replay.capture("before", BASE, work, inputs)
        after = replay.capture("after", Path(built["output_directory"]) / "mame-roms", work, inputs)
        result = compare(before, after)
        roms = Path(built["output_directory"]) / "mame-roms"
        runs = {"attract": sweep("attract", roms, work, 14000, BPDX_ATTRACT="1"),
                "two players": sweep("two-players", roms, work, 12000, BPDX_TWO="1")}
        for level in (2, 3, 4, 5, 6, 9, 16):
            runs[f"level {level}"] = sweep(f"level-{level}", roms, work, 7000, BPDX_LEVEL=str(level))
        result["other_runs"] = runs
        mazes = {maze for run in runs.values() for maze in run["maze_pointers"]}
        replay.require(mazes >= {"8028", "802a", "802c"}, f"not every maze was played: {mazes}")
    REPORT.mkdir(parents=True, exist_ok=True)
    (REPORT / "comparison.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    replay.require(not result["problem_count"], "unexpected difference")
    replay.require(all(result[key] for key in ("sound_board_output_identical", "sprite_color_writes_identical",
                                               "nvram_identical")), "outputs differ")


if __name__ == "__main__":
    main()
