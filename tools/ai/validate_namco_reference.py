#!/usr/bin/env python3
"""Check tools/ai/namco_reference.py against the original Pac-Man program in MAME.

Records three puckman games (coin, start, random joystick) and recomputes every direction
decision of a ghost out of the house and neither frightened nor eyes, at the moment its tile
advances ($4D0A-$4D11). Needs roms/puckman.zip. Captures are temporary."""

from __future__ import annotations

import collections
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/ai"))
import namco_reference as namco  # noqa: E402

NAMES = ["blinky", "pinky", "inky", "clyde"]


def capture(folder: Path, seed: int) -> None:
    folder.mkdir()
    env = {k: v for k, v in os.environ.items() if k not in {"DISPLAY", "WAYLAND_DISPLAY"}}
    env.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", OUT=str(folder), FRAMES="30000", SEED=str(seed))
    subprocess.run(["mame", "puckman", "-rompath", str(ROOT / "roms"), "-video", "none", "-sound", "none", "-nothrottle",
                    "-skip_gameinfo", "-homepath", str(folder), "-cfg_directory", str(folder), "-nvram_directory",
                    str(folder), "-autoboot_script", str(ROOT / "tools/mame/bpdx0032_pacman_capture.lua")],
                   cwd=folder, env=env, check=True, capture_output=True, timeout=900)


def check(folder: Path, totals: collections.Counter, misses: list) -> None:
    ram, video = (folder / "ram.bin").read_bytes(), (folder / "vram.bin").read_bytes()
    r = lambda f, a: ram[f * 1024 + a - 0x4C00]  # noqa: E731
    t = lambda f, a: (r(f, a), r(f, a + 1))  # noqa: E731

    def open_(tile):
        address = (0x4040 + ((tile[0] - 0x20) & 0xFF) + ((((tile[1] - 0x20) & 0xFF) << 5) & 0xFFFF)) & 0xFFFF  # $202D
        return not 0x4000 <= address < 0x4800 or video[address - 0x4000] & 0xC0 != 0xC0

    for f in range(31, len(ram) // 1024 - 1):
        if r(f, 0x4E00) != 3 or r(f, 0x4E04) != 3:
            continue
        for i, name in enumerate(NAMES):
            if t(f, 0x4D0A + 2 * i) == t(f - 1, 0x4D0A + 2 * i):
                continue
            if r(f, 0x4DA7 + i) or r(f, 0x4DAC + i) or any(r(g, 0x4DA0 + i) != 1 for g in range(f - 30, f + 1)):
                totals["skipped: frightened, eyes or near the house"] += 1
                continue
            previous = t(f - 1, 0x4D0A + 2 * i)
            color_at = 0x440 + (previous[0] - 0x20) + (previous[1] - 0x20) * 32
            color = video[color_at] if 0x440 <= color_at < 0x800 else 0
            target = namco.targets(t(f, 0x4D39), t(f, 0x4D1C), t(f, 0x4D0A), t(f, 0x4D10),
                                   bool(r(f, 0x4DC1) & 1), bool(r(f, 0x4DB6)))[name]
            want = namco.step(previous, color, t(f, 0x4D0A + 2 * i), r(f - 1, 0x4D28 + i), r(f - 1, 0x4D2C + i),
                              bool(r(f - 1, 0x4DB1 + i)), target, open_)
            got = r(f, 0x4D2C + i)
            totals[f"{name} {'match' if got == want else 'MISMATCH'}"] += 1
            if got != want and len(misses) < 10:
                misses.append({"folder": folder.name, "frame": f, "ghost": name, "got": got, "want": want})


def main() -> None:
    totals, misses = collections.Counter(), []
    with tempfile.TemporaryDirectory(prefix="bpdx0032-pacman-") as directory:
        for seed in (1, 2, 3):
            folder = Path(directory) / f"game-{seed}"
            capture(folder, seed)
            check(folder, totals, misses)
    report = {"decisions": dict(sorted(totals.items())), "mismatches": misses}
    out = ROOT / "artifacts/analysis/0032-namco-ai"
    out.mkdir(parents=True, exist_ok=True)
    (out / "pacman_reference.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    if misses or not any("match" in k for k in totals):
        raise SystemExit("FAILED")


if __name__ == "__main__":
    main()
