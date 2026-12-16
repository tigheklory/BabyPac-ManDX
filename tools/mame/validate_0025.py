#!/usr/bin/env python3
"""Bounded MAME regression for the Prompt 0025 variable-length relocation.

Four ROM sets run the same authentic-input scenarios in isolated directories:

* stock    - the owner's archive
* repeat   - the same archive again, proving the capture is deterministic
* timing   - ORIGINAL layout plus only the experiment's extra cycles (no byte moves)
* candidate- the relocated experimental set

``timing`` versus ``candidate`` isolates relocation and must match exactly, including
the recorded WAV. ``stock`` versus ``candidate`` measures the small timing change and
is reported as measured; a differing WAV is never described as identical.
"""

from __future__ import annotations

import argparse
from array import array
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import wave
import zipfile


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/semantic"))
import mc6809_relocator as relocator  # noqa: E402

SPEC = ROOT / "specs/semantic/experiments/0025_variable_setup_dispatch.json"
EXPERIMENT = ROOT / "artifacts/semantic/experiments/0025-variable-setup-dispatch"
OUTPUT = ROOT / "artifacts/analysis/0025-variable-setup-dispatch/comparison.json"
CAPTURES = ("audio.wav", "dac.bin", "pia.bin", "pixels.bin", "vram.bin", "nvram/babypac/nvram")
RAM_SIZE, STACK_START, SAMPLE_PERIOD = 0x400, 0x380, 30
# Target/player Y,X and the four direction/node/Y/X ghost records (Prompts 0012-0014).
ACTOR_STATE = {0x6006, 0x6007, *range(0x6015, 0x6025)}
MAX_TRANSIENT_FRAMES = 4
SAMPLE_SIZES = {"pixels.bin": 280 * 216 * 4, "vram.bin": 0x4000}


def build_timing_control(stock: Path, destination: Path, spec: dict) -> None:
    """Apply tail-merge branches at their original addresses, padded to original size."""
    with zipfile.ZipFile(stock) as source:
        members = {name: bytearray(source.read(name)) for name in source.namelist()}
    u9 = members["891-16-u09.764"]
    for item in spec["replacements"]:
        if item["equivalence"] != "tail_merge":
            continue  # index_offset_widening adds no cycles
        start, tail = int(item["original_start"], 0), int(item["tail_start"], 0)
        expected = bytes.fromhex(item["expected_hex"])
        offset = start - 0x8000
        if u9[offset:offset + len(expected)] != expected:
            raise SystemExit("timing control precondition failed")
        # The NOP padding follows an unconditional branch and is never executed.
        u9[offset:offset + len(expected)] = bytes([0x20, tail - start - 2]).ljust(len(expected), b"\x12")
    u9[0] = (u9[0] + 0xFF - sum(u9)) & 0xFF
    destination.parent.mkdir(parents=True)
    with zipfile.ZipFile(destination, "w") as output:
        for name, data in members.items():
            output.writestr(name, bytes(data))


def capture(rompath: Path, scenario: str, directory: Path) -> None:
    directory.mkdir(parents=True)
    environment = {key: value for key, value in os.environ.items()
                   if key not in {"DISPLAY", "WAYLAND_DISPLAY"}}
    environment.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy",
                       BPDX_CAPTURE_DIR=str(directory), BPDX_SCENARIO=scenario,
                       BPDX_WATCH_FIRST="8300", BPDX_WATCH_LAST="8425")
    command = [os.environ.get("MAME_BIN", "mame"), "babypac", "-rompath", str(rompath),
               "-homepath", str(directory), "-cfg_directory", str(directory / "cfg"),
               "-nvram_directory", str(directory / "nvram")]
    for option in ("state", "input", "snapshot", "diff", "comment"):
        command += [f"-{option}_directory", str(directory)]
    command += ["-video", "none", "-sound", "none", "-nothrottle", "-skip_gameinfo",
                "-seconds_to_run", "150", "-wavwrite", str(directory / "audio.wav"),
                "-autoboot_script", str(ROOT / "tools/mame/bpdx_regression.lua")]
    result = subprocess.run(command, cwd=directory, env=environment, capture_output=True,
                            text=True, timeout=600)
    frames = {"maze": 6200, "extended": 6400}[scenario]
    if result.returncode or (directory / "ram.bin").stat().st_size != frames * RAM_SIZE:
        raise SystemExit(f"capture failed: {directory.name}\n{result.stdout}{result.stderr}")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def records(path: Path, size: int) -> list[bytes]:
    data = path.read_bytes()
    return [data[index:index + size] for index in range(0, len(data), size)]


def ram_differences(left: bytes, right: bytes) -> list[tuple[int, int]]:
    result = []
    for start in range(0, len(left), RAM_SIZE):
        if left[start:start + RAM_SIZE] != right[start:start + RAM_SIZE]:
            result.extend((start, offset) for offset in range(RAM_SIZE)
                          if left[start + offset] != right[start + offset])
    return result


def check_relocated_stack(timing: bytes, candidate: bytes, shifts: list) -> int:
    """Every RAM difference must be a stacked code address moved by the layout."""
    differences = ram_differences(timing, candidate)
    for start, offset in differences:
        if offset < STACK_START:
            raise SystemExit(f"non-stack RAM differs at {0x6000 + offset:04X}")
        # The byte may be either half of the address; only one half can change here.
        for high in (offset - 1, offset):
            old = int.from_bytes(timing[start + high:start + high + 2], "big")
            new = int.from_bytes(candidate[start + high:start + high + 2], "big")
            if 0x8300 <= old < 0x8426 and new == relocator.new_target_offset(old, shifts):
                break
        else:
            raise SystemExit(f"unexplained stack byte at {0x6000 + offset:04X}")
    return len(differences)


def transient_state(stock: bytes, candidate: bytes) -> dict:
    """Classify non-stack RAM differences at the once-per-frame sampling points.

    A few cycles can move a sample across an interrupt handler's intermediate write
    (for example $6025, set at $A0FF and cleared at $A106). Such bytes must re-converge
    quickly. Player/ghost position and direction records must never differ at all.
    """
    frames: dict[int, list[int]] = {}
    for start, offset in ram_differences(stock, candidate):
        if offset < STACK_START:
            frames.setdefault(offset, []).append(start // RAM_SIZE + 1)
    last = len(stock) // RAM_SIZE
    longest = 0
    for offset, values in frames.items():
        address = 0x6000 + offset
        if address in ACTOR_STATE:
            raise SystemExit(f"actor state differs from stock at {address:04X}")
        run = 1
        for prior, current in zip([None, *values], values):
            run = run + 1 if prior == current - 1 else 1
            longest = max(longest, run)
        if longest > MAX_TRANSIENT_FRAMES or values[-1] == last:
            raise SystemExit(f"game state does not re-converge at {address:04X}")
    return {"actor_records_identical_every_frame": True,
            "longest_consecutive_difference_frames": longest,
            "different_sample_counts": {f"0x{0x6000 + offset:04X}": len(values)
                                        for offset, values in sorted(frames.items())}}


def envelope(path: Path) -> tuple[list[float], int]:
    with wave.open(str(path)) as source:
        channels, rate = source.getnchannels(), source.getframerate()
        samples = array("h", source.readframes(source.getnframes()))[::channels]
    window = rate // 10
    levels = []
    for start in range(0, len(samples) - window + 1, window):
        part = samples[start:start + window]
        mean = sum(part) / window
        levels.append(math.sqrt(sum((value - mean) ** 2 for value in part) / window))
    return levels, len(samples)


def compare_to_stock(stock: Path, candidate: Path) -> dict:
    report = {"identical_captures": [name for name in CAPTURES
                                     if digest(stock / name) == digest(candidate / name)]}
    report["different_captures"] = [name for name in CAPTURES
                                    if name not in report["identical_captures"]]
    old, new = records(stock / "pia.bin", 6), records(candidate / "pia.bin", 6)
    if [item[4:] for item in old] != [item[4:] for item in new]:
        raise SystemExit("ordered U7 PIA write values differ from stock")
    shifts = [abs(int.from_bytes(a[:4], "big") - int.from_bytes(b[:4], "big"))
              for a, b in zip(old, new)]
    report["pia"] = {"writes": len(old), "ordered_values_identical": True,
                     "writes_in_adjacent_frame": sum(map(bool, shifts)),
                     "maximum_frame_shift": max(shifts)}
    report["dac_write_counts"] = [len(records(path / "dac.bin", 5)) for path in (stock, candidate)]
    for name, size in SAMPLE_SIZES.items():
        pairs = list(zip(records(stock / name, size), records(candidate / name, size), strict=True))
        report[name] = {"samples": len(pairs), "different_sample_frames": [
            (index + 1) * SAMPLE_PERIOD for index, pair in enumerate(pairs) if pair[0] != pair[1]]}
    report["non_stack_ram"] = transient_state(
        (stock / "ram.bin").read_bytes(), (candidate / "ram.bin").read_bytes())
    (left, left_count), (right, right_count) = (envelope(path / "audio.wav")
                                                for path in (stock, candidate))
    changed = [abs(20 * math.log10((b + 1) / (a + 1))) for a, b in zip(left, right, strict=True)]
    report["wav"] = {
        "byte_identical": "audio.wav" in report["identical_captures"],
        "samples_per_channel": [left_count, right_count],
        "envelope_windows_100ms": len(changed), "largest_envelope_change_db": round(max(changed), 3),
        "windows_changed_over_1db": sum(value > 1 for value in changed)}
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", type=Path, default=EXPERIMENT)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--keep", type=Path, help="move raw captures to this new directory")
    args = parser.parse_args()
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    shifts = [(int(item["original_start"], 0),
               len(bytes.fromhex(item["replacement_hex"])) - len(bytes.fromhex(item["expected_hex"])))
              for item in spec["replacements"]]
    candidate_roms = args.experiment.resolve() / "mame-roms"
    if not (candidate_roms / "babypac.zip").is_file():
        raise SystemExit("build the experiment first: make semantic-relocation-0025")
    work = Path(tempfile.mkdtemp(prefix="bpdx-0025-"))
    try:
        build_timing_control(ROOT / "roms/babypac.zip", work / "timing-roms/babypac.zip", spec)
        sets = {"stock": ROOT / "roms", "repeat": ROOT / "roms",
                "timing": work / "timing-roms", "candidate": candidate_roms}
        jobs = [(name, scenario) for scenario in ("maze", "extended") for name in sets]
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda job: capture(
                sets[job[0]], job[1], work / f"{job[1]}-{job[0]}"), jobs))
        report = {"schema_version": "bpdx.0025-mame-comparison.v1",
                  "candidate_archive_sha256": digest(candidate_roms / "babypac.zip"),
                  "limits": "MAME 0.276 only; not manual gameplay or cabinet verification.",
                  "scenarios": {}}
        for scenario in ("maze", "extended"):
            paths = {name: work / f"{scenario}-{name}" for name in sets}
            for name in (*CAPTURES, "ram.bin", "coverage.txt"):
                if digest(paths["stock"] / name) != digest(paths["repeat"] / name):
                    raise SystemExit(f"stock capture is not deterministic: {scenario} {name}")
            for name in CAPTURES:
                if digest(paths["timing"] / name) != digest(paths["candidate"] / name):
                    raise SystemExit(f"relocation changed {scenario} {name}")
            covered = len((paths["candidate"] / "coverage.txt").read_text().splitlines())
            report["scenarios"][scenario] = {
                "stock_repeat_identical": True,
                "relocation_only": {
                    "reference": "timing control: original layout with the same added cycles",
                    "identical_captures": list(CAPTURES),
                    "stacked_moved_address_bytes": check_relocated_stack(
                        (paths["timing"] / "ram.bin").read_bytes(),
                        (paths["candidate"] / "ram.bin").read_bytes(), shifts)},
                "versus_stock": compare_to_stock(paths["stock"], paths["candidate"]),
                "window_bytes_fetched_at_runtime": f"{covered}/{0x8426 - 0x8300}",
                "capture_sha256": {name: {item: digest(paths[name] / item) for item in CAPTURES}
                                   for name in ("stock", "timing", "candidate")},
            }
        data = json.dumps(report, indent=2, sort_keys=True) + "\n"
        print(data, end="")
        if args.output.exists() and args.output.read_text(encoding="utf-8") != data:
            raise SystemExit(f"{args.output} holds a different result; choose a new --output")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(data, encoding="utf-8")
    finally:
        if args.keep:
            shutil.move(work, args.keep)
        else:
            shutil.rmtree(work)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
