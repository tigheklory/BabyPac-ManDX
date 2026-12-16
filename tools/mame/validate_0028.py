#!/usr/bin/env python3
"""Compare the exported Baby Pac-Man ghost previews with real MAME pixels.

The recorded 0026 game is replayed on the stock and 0026 ROMs. Each sampled ghost
with no other sprite nearby is compared, upright, with the exported 16x16 PNG.
Captures stay in a temporary directory; only a JSON report is kept."""

from __future__ import annotations

import collections
import json
import os
from pathlib import Path
import subprocess
import tempfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
ARTWORK = ROOT / "artifacts/graphics/0028-ghost-artwork"
INPUTS = ROOT / "artifacts/analysis/0026-individual-ghost-colors/inputs.txt"
REPORT = ROOT / "artifacts/analysis/0028-ghost-graphics/pixel_comparison.json"
SETS = {"stock": ROOT / "roms",
        "prompt-0026": ROOT / "artifacts/semantic/experiments/0026-individual-ghost-colors/mame-roms"}
FRAMES, EVERY = 17000, 7
# Baby Pac-Man himself borrows sprite 0 in a between-screen animation ($9739, $819F).
NOT_GHOSTS = {(0, 0x0C, 0x01), (0, 0x0C, 0x0A)}
BORDER_X, BORDER_Y = 12, 13  # MAME border, including the TMS9928A's Y+1
HEIGHT = 216


def capture(roms: Path, work: Path) -> None:
    environment = {key: value for key, value in os.environ.items()
                   if key not in {"DISPLAY", "WAYLAND_DISPLAY"}}
    environment.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", BPDX_CAPTURE_DIR=str(work),
                       BPDX_FRAMES=str(FRAMES), BPDX_SHOT_EVERY=str(EVERY), BPDX_INPUTS=str(INPUTS))
    command = [os.environ.get("MAME_BIN", "mame"), "babypac", "-rompath", str(roms),
               "-homepath", str(work), "-cfg_directory", str(work / "cfg"),
               "-nvram_directory", str(work / "nvram"), "-snapshot_directory", str(work / "snap"),
               "-video", "none", "-sound", "none", "-nothrottle", "-skip_gameinfo",
               "-seconds_to_run", "600",
               "-autoboot_script", str(ROOT / "tools/mame/bpdx0028_ghost_frames.lua")]
    result = subprocess.run(command, cwd=work, env=environment, capture_output=True, text=True, timeout=900)
    if result.returncode or not (work / "shots.csv").exists():
        raise SystemExit(f"capture failed\n{result.stdout}{result.stderr}")


def compare(name: str, work: Path) -> dict:
    manifest = json.loads((ARTWORK / "baby-pac-man/manifest.json").read_text())
    previews = {}
    for frame in manifest["frames"]:
        for item in frame["previews"]:
            if item["palette_set"] == name:
                key = (int(frame["sat_pattern_index"], 0), int(item["tms9928a_color"], 0), item["sat_entry"])
                with Image.open(ARTWORK / item["file"]) as image:
                    previews[key] = (item["file"], image.convert("RGBA"))
    counts = {file: collections.Counter() for file, _ in previews.values()}
    unknown, misses = set(), []
    for line in (work / "shots.csv").read_text().splitlines():
        shot, values = line.split(",")
        data = bytes.fromhex(values)
        sprites = []
        for slot in range(10):
            if data[slot * 4] == 0xD0:
                break
            sprites.append(tuple(data[slot * 4:slot * 4 + 4]))
        screen = None
        for slot, (y, x, pattern, color) in enumerate(sprites[:4]):
            if y > 175 or x > 240 or color & 0x80 or color & 15 == 0:
                continue
            key = next((item for item in ((pattern, color & 15, slot), (pattern, color & 15, None))
                        if item in previews), None)
            if key is None:
                if (slot, pattern, color) not in NOT_GHOSTS:
                    unknown.add((slot, pattern, color))
                continue
            near = {other for other, item in enumerate(sprites) if other != slot and item[3] & 15
                    and abs(y - item[0]) < 17 and abs(x - item[1]) < 17}
            if any(other < slot for other in near):
                continue  # A lower-numbered sprite is drawn over this one.
            crowded = sum(abs(y - item[0]) < 16 for item in sprites[:slot]) >= 4
            if screen is None:
                with Image.open(work / "snap" / f"{int(shot):05d}.png") as image:
                    screen = image.convert("RGB")
            left, top = HEIGHT - 16 - (y + BORDER_Y), x + BORDER_X
            seen = screen.crop((left, top, left + 16, top + 16))
            file, image = previews[key]
            pairs = [(image.getpixel((i, j)), seen.getpixel((i, j))) for j in range(16) for i in range(16)]
            ink = all(wanted[:3] == pixel for wanted, pixel in pairs if wanted[3])
            rgb = next(wanted[:3] for wanted, _ in pairs if wanted[3])
            counts[file]["samples"] += 1
            counts[file]["all ghost pixels match"] += ink
            if not near:
                counts[file]["samples without a neighbor"] += 1
                counts[file]["also no ghost color on transparent pixels"] += ink and all(
                    pixel != rgb for wanted, pixel in pairs if not wanted[3])
            if not ink:
                misses.append({"frame": int(shot), "slot": slot, "y": y, "x": x, "crowded_line": crowded,
                               "matching_pixels": sum(w[:3] == p for w, p in pairs if w[3]),
                               "ghost_pixels": sum(w[3] > 0 for w, _ in pairs)})
    notes = (work / "notes.txt").read_text().splitlines()
    return {"previews": counts, "unexpected_pattern_or_color": sorted(unknown), "notes": notes, "mismatched_samples": misses,
            "not_seen": sorted(file for file, item in counts.items() if not item["samples"])}


def main() -> None:
    report = {}
    for name, roms in SETS.items():
        with tempfile.TemporaryDirectory(prefix="bpdx0028-") as directory:
            capture(roms, Path(directory))
            report[name] = compare(name, Path(directory))
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    for name, item in report.items():
        if item["unexpected_pattern_or_color"] or "pattern table compared 33 times, different 0" not in item["notes"]:
            raise SystemExit(f"{name}: unexpected ghost pattern or changed pattern table")
        if any(miss["matching_pixels"] for miss in item["mismatched_samples"]):
            raise SystemExit(f"{name}: a visible ghost differs from its exported frame")
        for file, count in item["previews"].items():
            if count["samples"] and (
                    not count["all ghost pixels match"]
                    or count["samples without a neighbor"] and not count["also no ghost color on transparent pixels"]):
                raise SystemExit(f"{name}: never matched {file}")


if __name__ == "__main__":
    main()
