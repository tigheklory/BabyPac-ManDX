#!/usr/bin/env python3
"""Replay the recorded 0026 game on the 0026 ROM and a ghost-artwork build.

Everything except the declared sprite pattern bytes must be identical. Pixel
differences must stay inside ghost sprite cells. A few upright screenshots are kept."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import struct
import tempfile

from PIL import Image

import validate_0026 as replay

BUILDS = replay.ROOT / "artifacts/semantic/experiments"
VRAM = 0x4000
SHOTS = (4160, 4368, 4548, 6684, 15636)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", nargs="?", default="ghost-artwork-build-01")
    name = parser.parse_args().build
    report_dir = replay.ROOT / "artifacts/analysis" / name
    audit = json.loads((BUILDS / name / "build_audit.json").read_text())
    patterns = {0x3800 + int(item, 0) - 0xF4C2 for item in audit["changed_bytes"] if int(item, 0) >= 0xF4C2}
    require = replay.require
    with tempfile.TemporaryDirectory(prefix="bpdx-art-") as directory:
        work = Path(directory)
        inputs = replay.REPORT / "inputs.txt"
        before = replay.capture("before", replay.CANDIDATE, work, inputs)
        after = replay.capture("after", BUILDS / name / "mame-roms", work, inputs)
        for item in ("states.bin", "sat_color_writes.csv", "pia.bin", "audio.wav"):
            require(replay.digest(before / item) == replay.digest(after / item), f"{item} differs")
        require(replay.nvram(before) == replay.nvram(after), "NVRAM differs")
        left, right = (before / "vram.bin").read_bytes(), (after / "vram.bin").read_bytes()
        require(len(left) == len(right), "VRAM sample count differs")
        moved = {index % VRAM for index in range(len(left)) if left[index] != right[index]}
        require(moved == patterns, f"VRAM differs beyond the two patterns: {moved ^ patterns}")

        states = (after / "states.bin").read_bytes()
        report_dir.mkdir(parents=True, exist_ok=True)
        screens = changed = 0
        size = replay.PIXELS
        with (before / "pixels.bin").open("rb") as a, (after / "pixels.bin").open("rb") as b:
            while (one := a.read(size)) and (two := b.read(size)):
                frame = struct.unpack("<I", two[:4])[0]
                screens += 1
                if frame in SHOTS:
                    image = Image.frombytes("RGB", (replay.WIDTH, replay.HEIGHT), two[4:], "raw", "BGRX")
                    image.transpose(Image.Transpose.ROTATE_270).resize((648, 840), Image.Resampling.NEAREST) \
                        .save(report_dir / f"frame-{frame:05d}.png")
                if one == two:
                    continue
                changed += 1
                cells = []
                for shown in (frame, frame - 1):  # Sprites may move between scan-out and sampling.
                    sat = states[(shown - 1) * replay.STATE + replay.RAM:][:16]
                    # TMS9928A rows above 224 wrap to just above the screen.
                    cells += [(sat[i + 1] + 12, sat[i] + 13 - (256 if sat[i] > 224 else 0))
                              for i in range(0, 16, 4)]
                for index in range(4, size, 4):
                    if one[index:index + 4] != two[index:index + 4]:
                        y, x = divmod(index // 4 - 1, replay.WIDTH)
                        require(any(0 <= x - cx < 16 and 0 <= y - cy < 16 for cx, cy in cells),
                                f"frame {frame}: pixel {x},{y} changed outside a ghost")
        require(changed > 0, "the new art never appeared")
    report = {"build": name, "frames": replay.FRAMES, "identical": ["RAM and sprite attributes in every frame",
              "sprite color writes", "PIA writes", "audio", "NVRAM"],
              "vram_addresses_changed": [f"0x{item:04X}" for item in sorted(moved)],
              "screens_compared": screens, "screens_with_new_art": changed}
    (report_dir / "comparison.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "vram_addresses_changed"}, indent=2))


if __name__ == "__main__":
    main()
