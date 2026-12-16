#!/usr/bin/env python3
"""Replay one recorded game on the stock and 0026 ROMs and require that only the
declared ghost colors differ. Captures go to a temporary directory, the report
and screenshots to ignored artifacts."""

from __future__ import annotations

import collections
import csv
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
CANDIDATE = ROOT / "artifacts/semantic/experiments/0026-individual-ghost-colors/mame-roms"
REPORT = ROOT / "artifacts/analysis/0026-individual-ghost-colors"
FRAMES, SHOT_EVERY = 17000, 4
RAM, SAT = 0x400, 0x28
STATE = RAM + SAT
WIDTH, HEIGHT = 280, 216
PIXELS = 4 + WIDTH * HEIGHT * 4
GHOSTS = (("Binky", {0x06: 0x08}, 0x08), ("Sly", {0x0C: 0x0A, 0x02: 0x0A}, 0x0A),
          ("Pippy", {}, 0x0D), ("Dinky", {}, 0x07))
NORMAL_WRITERS = {"949B", "A668", "A677", "A686", "A693", "AD4C", "B0C6", "B4CE", "B8AE"}
RESPAWN_WRITERS = {"AD4C", "B0C6", "B4CE", "B8AE"}
# Screens where the ghosts are on the maze: $602A bit 6 is live maze play.
PLAY_BIT = 0x40
GAME_START = 1000  # Earlier frames are power-on self-tests and attract mode.


def capture(name: str, rompath: Path, work: Path, inputs: Path | None) -> Path:
    directory = work / name
    directory.mkdir()
    environment = {key: value for key, value in os.environ.items()
                   if key not in {"DISPLAY", "WAYLAND_DISPLAY"}}
    environment.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy",
                       BPDX_CAPTURE_DIR=str(directory), BPDX_FRAMES=str(FRAMES),
                       BPDX_SHOTS=str(SHOT_EVERY), BPDX_SHOT_TO=str(FRAMES))
    if inputs:
        environment["BPDX_INPUTS"] = str(inputs)
    command = [os.environ.get("MAME_BIN", "mame"), "babypac", "-rompath", str(rompath),
               "-homepath", str(directory), "-cfg_directory", str(directory / "cfg"),
               "-nvram_directory", str(directory / "nvram")]
    for option in ("state", "input", "snapshot", "diff", "comment"):
        command += [f"-{option}_directory", str(directory)]
    command += ["-video", "none", "-sound", "none", "-nothrottle", "-skip_gameinfo",
                "-seconds_to_run", "600", "-wavwrite", str(directory / "audio.wav"),
                "-autoboot_script", str(ROOT / "tools/mame/bpdx0026_ghost_colors.lua")]
    result = subprocess.run(command, cwd=directory, env=environment, capture_output=True,
                            text=True, timeout=900)
    if result.returncode or (directory / "states.bin").stat().st_size != FRAMES * STATE:
        raise SystemExit(f"capture failed: {name}\n{result.stdout}{result.stderr}")
    return directory


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1 << 20):
            value.update(block)
    return value.hexdigest()


def nvram(directory: Path) -> dict[str, str]:
    return {str(path.relative_to(directory)): digest(path)
            for path in sorted((directory / "nvram").rglob("*")) if path.is_file()}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"FAILED: {message}")


def compare_writes(stock: Path, candidate: Path) -> dict:
    """Same writer, frame and address for every color write; only declared values move."""
    left = list(csv.reader((stock / "sat_color_writes.csv").open()))[1:]
    right = list(csv.reader((candidate / "sat_color_writes.csv").open()))[1:]
    require(len(left) == len(right), "number of sprite color writes differs")
    counts: dict = collections.Counter()
    for a, b in zip(left, right):
        require(a[:3] == b[:3], f"color write order differs: {a} {b}")
        before, after, address = int(a[3], 16), int(b[3], 16), int(a[2], 16)
        slot = (address - 0x1B03) // 4
        expected = before
        if a[1] in NORMAL_WRITERS and slot < 4:
            expected = GHOSTS[slot][1].get(before, before)
            # Respawn writers also hold $04 while the ghost is still frightened.
            held = a[1] in RESPAWN_WRITERS and before == after == 0x04
            require(held or after == GHOSTS[slot][2], f"wrong normal color: {b}")
        require(after == expected, f"unexpected color value: {a} {b}")
        require(not (a[1] in NORMAL_WRITERS and after & 0xF0), f"attribute bits set: {b}")
        counts[(a[1], a[2], a[3], b[3])] += 1
    return {f"{w} {a} {x}->{y}": n for (w, a, x, y), n in sorted(counts.items())
            if int(w, 16) < 0xE000 and w != "80EA"}


def compare_states(stock: Path, candidate: Path) -> dict:
    left, right = (stock / "states.bin").read_bytes(), (candidate / "states.bin").read_bytes()
    ram_differences, colors = collections.Counter(), collections.defaultdict(collections.Counter)
    sequences = [[] for _ in GHOSTS]
    levels = set()
    for frame in range(FRAMES):
        a = left[frame * STATE:(frame + 1) * STATE]
        b = right[frame * STATE:(frame + 1) * STATE]
        if a != b:
            for offset in range(STATE):
                if a[offset] == b[offset]:
                    continue
                if offset < RAM:
                    ram_differences[offset] += 1
                else:
                    sat = offset - RAM
                    require(sat % 4 == 3 and sat < 16, f"non-ghost sprite byte differs: {sat:02X}")
                    require(b[offset] == GHOSTS[sat // 4][1].get(a[offset]),
                            f"undeclared sprite color at frame {frame + 1}")
        if frame < GAME_START or not b[0x2A] & PLAY_BIT:
            for sequence in sequences:
                sequence.append(None)
            continue
        levels.add(b[0x39])
        for index, (name, _, _) in enumerate(GHOSTS):
            if b[0x12] & (1 << index):
                state = "caught (score shown)"
            elif b[0x12] & (0x10 << index):
                state = "eyes or respawning"
            elif b[0x08] & 0x0F & (8 >> index):
                state = "frightened"
            else:
                state = "normal"
            value = b[RAM + index * 4 + 3]
            colors[name][f"{state}: ${value:02X} level {b[0x39]}"] += 1
            sequences[index].append(state)
    transitions = {}
    for (name, _, _), sequence in zip(GHOSTS, sequences):
        counter = collections.Counter(
            f"{x} -> {y}" for x, y in zip(sequence, sequence[1:]) if x and y and x != y)
        transitions[name] = dict(sorted(counter.items()))
    # $6108-$612F is the spawn-template staging copy. $6300-$63FF holds the stack.
    for offset in ram_differences:
        staged = offset in (0x10B, 0x10F)
        require(staged or offset >= 0x380, f"game RAM differs at $6{offset:03X}")
    return {"ram_addresses_differing": {f"$6{key:03X}": value
                                        for key, value in sorted(ram_differences.items())},
            "ghost_colors_by_state_frames": {key: dict(sorted(value.items()))
                                             for key, value in colors.items()},
            "ghost_state_transitions": transitions, "levels_played": sorted(levels)}


def compare_vram(stock: Path, candidate: Path) -> dict:
    left, right = (stock / "vram.bin").read_bytes(), (candidate / "vram.bin").read_bytes()
    require(len(left) == len(right), "VRAM sample count differs")
    addresses = collections.Counter(index % 0x4000 for index, (a, b) in enumerate(zip(left, right)) if a != b)
    require(set(addresses) <= {0x1B03, 0x1B07}, f"unexpected VRAM differences {addresses}")
    return {"samples": len(left) // 0x4000,
            "addresses_differing": {f"${key:04X}": value for key, value in addresses.items()}}


def compare_pixels(stock: Path, candidate: Path) -> dict:
    """Count every changed pixel by its exact RGB swap."""
    swaps, frames, total = collections.Counter(), 0, 0
    with (stock / "pixels.bin").open("rb") as a, (candidate / "pixels.bin").open("rb") as b:
        while one := a.read(PIXELS):
            two = b.read(PIXELS)
            total += 1
            require(one[:4] == two[:4], "pixel frame numbers differ")
            if one == two:
                continue
            frames += 1
            for index in range(4, PIXELS, 4):
                if one[index:index + 4] != two[index:index + 4]:
                    swaps[(one[index:index + 3][::-1].hex(), two[index:index + 3][::-1].hex())] += 1
    return {"sampled_frames": total, "frames_with_changes": frames,
            "rgb_swaps": {f"{x} -> {y}": n for (x, y), n in swaps.most_common()}}


def screenshot(directory: Path, frame: int) -> Image.Image:
    with (directory / "pixels.bin").open("rb") as stream:
        stream.seek((frame // SHOT_EVERY - 1) * PIXELS)
        record = stream.read(PIXELS)
    require(struct.unpack_from("<I", record)[0] == frame, "screenshot frame mismatch")
    return Image.frombytes("RGB", (WIDTH, HEIGHT), record[4:], "raw", "BGRX").rotate(-90, expand=True)


def evidence_sheet(stock: Path, candidate: Path) -> tuple[Image.Image, list[dict]]:
    """First sampled frame of each state, stock above candidate."""
    data = (candidate / "states.bin").read_bytes()
    wanted = {
        "normal": lambda r, c, seen: r[0x39] == 1 and c == [8, 10, 13, 7] and r[8] == 0x70,
        "frightened": lambda r, c, seen: c == [4] * 4 and r[8] & 0x0F == 0x0F and r[0x12] == 0,
        "flashing": lambda r, c, seen: c.count(0x0E) >= 3 and r[0x12] == 0,
        "eyes": lambda r, c, seen: c.count(0x0F) >= 1 and r[0x12] & 0x0F == 0 and c.count(4) >= 1,
        "recovered": lambda r, c, seen: "eyes" in seen and c == [8, 10, 13, 7]
        and r[8] == 0x70 and r[0x12] == 0,
        "level 2": lambda r, c, seen: r[0x39] == 2 and c == [8, 10, 13, 7] and r[8] == 0x70,
    }
    apart = {"normal", "recovered", "level 2"}  # Every ghost must be individually visible.
    seen: dict[str, int] = {}
    for frame in range(GAME_START, FRAMES + 1, SHOT_EVERY):
        record = data[(frame - 1) * STATE:frame * STATE]
        if record[0x2A] & PLAY_BIT:
            colors = [record[RAM + index * 4 + 3] for index in range(4)]
            spots = [(record[RAM + n * 4], record[RAM + n * 4 + 1]) for n in range(4)]
            separated = all(max(abs(a[0] - b[0]), abs(a[1] - b[1])) >= 16
                            for n, a in enumerate(spots) for b in spots[n + 1:])
            for name, test in wanted.items():
                if name not in seen and (separated or name not in apart) and test(record, colors, seen):
                    seen[name] = frame
                    break
    require(set(seen) == set(wanted), f"states not photographed: {set(wanted) - set(seen)}")
    sheet = Image.new("RGB", (HEIGHT * len(wanted), WIDTH * 2 + 14))
    draw, evidence = ImageDraw.Draw(sheet), []
    for column, name in enumerate(wanted):
        frame = seen[name]
        sheet.paste(screenshot(stock, frame), (column * HEIGHT, 14))
        sheet.paste(screenshot(candidate, frame), (column * HEIGHT, 14 + WIDTH))
        draw.text((column * HEIGHT + 4, 1), f"{name}, frame {frame}", fill="white")
        sat = {label: (directory / "states.bin").read_bytes()[
            (frame - 1) * STATE + RAM:(frame - 1) * STATE + RAM + 16].hex(" ", 4)
            for label, directory in (("stock", stock), ("candidate", candidate))}
        evidence.append({"state": name, "frame": frame, "sat_y_x_pattern_color": sat})
    return sheet, evidence


def main() -> int:
    keep = os.environ.get("BPDX_KEEP_CAPTURES")
    with tempfile.TemporaryDirectory(prefix="bpdx-0026-") as temporary:
        work = Path(keep) if keep else Path(temporary)
        recorded = capture("recorded", ROOT / "roms", work, None)
        inputs = recorded / "inputs.txt"
        stock = capture("stock", ROOT / "roms", work, inputs)
        candidate = capture("candidate", CANDIDATE, work, inputs)
        for name in ("states.bin", "vram.bin", "pia.bin", "audio.wav", "inputs.txt"):
            require(digest(recorded / name) == digest(stock / name), f"stock replay is not repeatable: {name}")
        for name in ("pia.bin", "audio.wav", "inputs.txt"):
            require(digest(stock / name) == digest(candidate / name), f"{name} differs from stock")
        require(nvram(stock) == nvram(candidate), "NVRAM differs from stock")
        report = {
            "frames": FRAMES, "input_events": len(inputs.read_text().splitlines()),
            "stock_replay_repeatable": True, "wav_pia_nvram_inputs_identical": True,
            "wav_sha256": digest(candidate / "audio.wav"),
            "candidate_archive_sha256": digest(CANDIDATE / "babypac.zip"),
            "color_writes": compare_writes(stock, candidate),
            "states": compare_states(stock, candidate),
            "vram": compare_vram(stock, candidate), "pixels": compare_pixels(stock, candidate)}
        sheet, report["screenshots"] = evidence_sheet(stock, candidate)
        REPORT.mkdir(parents=True, exist_ok=True)
        sheet.save(REPORT / "ghost_colors_stock_vs_0026.png", optimize=True)
        (REPORT / "comparison.json").write_text(json.dumps(report, indent=2) + "\n")
        (REPORT / "inputs.txt").write_bytes(inputs.read_bytes())
        (REPORT / "state_notes.txt").write_bytes((recorded / "notes.txt").read_bytes())
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
