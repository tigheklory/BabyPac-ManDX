#!/usr/bin/env python3
"""Run the Prompt 0032 MAME suite on a Namco AI build and require the results.

Games: one player, levels 2, 3, 7 and 16, two players, and three emulator-only fast-forward
runs (levels 1, 2 and 5) that move the scatter/chase counter close to each limit. Every ghost
decision committed outside frightened and eyes play is compared with tools/ai/baby_namco.py;
the schedule, the video interrupt and decision lengths are checked. Captures are temporary;
the report goes to artifacts/analysis/<build>/."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/ai"))
import baby_namco as ref  # noqa: E402
import compare_namco_runtime as compare  # noqa: E402

MAME = ROOT / "tools/mame"
RUNS = {"one player": {"BPDX_FRAMES": "16000"}, "level 2": {"BPDX_LEVEL": "2", "BPDX_FRAMES": "9000"},
        "level 3": {"BPDX_LEVEL": "3", "BPDX_FRAMES": "9000"}, "level 7": {"BPDX_LEVEL": "7", "BPDX_FRAMES": "8000"},
        "level 16": {"BPDX_LEVEL": "16", "BPDX_FRAMES": "8000"}, "two players": {"BPDX_TWO": "1", "BPDX_FRAMES": "12000"},
        "fast level 1": {"BPDX_FRAMES": "9000", "FAST": "1"}, "fast level 2": {"BPDX_LEVEL": "2", "BPDX_FRAMES": "9000", "FAST": "1"},
        "fast level 5": {"BPDX_LEVEL": "5", "BPDX_FRAMES": "9000", "FAST": "1"}}
CLOCK_CYCLES_PER_FRAME = 3579545 / 4 / 60


def run(name: str, settings: dict, roms: Path, namco: str, work: Path) -> Path:
    folder = work / name.replace(" ", "-")
    folder.mkdir()
    env = {k: v for k, v in os.environ.items() if k not in {"DISPLAY", "WAYLAND_DISPLAY"}}
    env.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", BPDX_CAPTURE_DIR=str(folder),
               BPDX_SWEEP=str(MAME / "bpdx0030_maze_sweep.lua"), BPDX_PLAYER=str(MAME / "bpdx0026_ghost_colors.lua"),
               BPDX_NEXT=str(MAME / "bpdx0032_ai_capture.lua"), BPDX_TIMING_OUT=str(folder / "timing.txt"),
               BPDX_NAMCO_AT=namco, **{k: v for k, v in settings.items() if k != "FAST"})
    if settings.get("FAST"):
        env["BPDX_FAST"] = str(MAME / "bpdx0032_fast_forward.lua")
    subprocess.run(["mame", "babypac", "-rompath", str(roms), "-video", "none", "-sound", "none", "-nothrottle",
                    "-skip_gameinfo", "-homepath", str(folder), "-cfg_directory", str(folder), "-nvram_directory",
                    str(folder / "nvram"), "-seconds_to_run", "900", "-autoboot_script", str(MAME / "bpdx0032_timing.lua")],
                   cwd=folder, env=env, check=True, capture_output=True, timeout=1200)
    return folder


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("build", type=Path)
    args = parser.parse_args()
    build = args.build.resolve()
    audit = json.loads((build / "build_audit.json").read_text())
    namco = ",".join([audit["placement"]["NAMCO"].split("$")[1]] +
                     [v.lstrip("$") for v in audit.get("decision_entries", {}).values()])
    image = compare.rom()
    slots = ref.slots_for_build(build)
    report = {"build": build.name, "slots": {str(g): p for g, p in slots.items()}, "runs": {}}
    with tempfile.TemporaryDirectory(prefix="bpdx0032-") as directory, concurrent.futures.ThreadPoolExecutor(4) as pool:
        work = Path(directory)
        jobs = {name: pool.submit(run, name, settings, build / "mame-roms", namco, work) for name, settings in RUNS.items()}
        interrupts, decisions = [], []
        for name, job in jobs.items():
            folder = job.result()
            result = {**compare.decisions(folder, image, slots), "schedule": compare.schedule(folder)}
            frames = (folder / "frames.bin").read_bytes()
            snaps = [frames[i:i + compare.SNAP] for i in range(0, len(frames), compare.SNAP)][600:]
            steps = [(b[0x02] - a[0x02]) & 0xFF for a, b in zip(snaps, snaps[1:]) if a[0x2A] & 0x40 and b[0x2A] & 0x40]
            result["play_frames"] = len(steps)
            result["missed_video_interrupts"] = sum(step != 1 for step in steps)
            times = [line.split() for line in (folder / "timing.txt").read_text().splitlines()]
            interrupts += [int(v) for k, v in times if k == "I"]
            decisions += [int(v) for k, v in times if k == "D"]
            report["runs"][name] = result
    report["cycles"] = {"cycles_per_frame": round(CLOCK_CYCLES_PER_FRAME),
                        "video_interrupt_median": statistics.median(interrupts), "video_interrupt_max": max(interrupts),
                        "decision_count": len(decisions), "decision_median": statistics.median(decisions),
                        "decision_max": max(decisions)}
    total = {"match": 0, "mismatch": 0}
    for result in report["runs"].values():
        for key, count in result["decisions"].items():
            total["mismatch" if "MISMATCH" in key else "match" if key.endswith(" match") else "other"] = \
                total.get("mismatch" if "MISMATCH" in key else "match" if key.endswith(" match") else "other", 0) + count
    report["totals"] = total
    out = ROOT / "artifacts/analysis" / build.name
    out.mkdir(parents=True, exist_ok=True)
    (out / "namco_validation.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"totals": total, "cycles": report["cycles"],
                      "per run": {n: {"match": sum(c for k, c in r["decisions"].items() if k.endswith(" match")),
                                      "missed interrupts": r["missed_video_interrupts"],
                                      "phases": sorted(int(p) for p in r["schedule"]["phase_frames"] if int(p) < 8),
                                      "restarts": r["schedule"]["restarts_after_start_positions"],
                                      "unrestarted": r["schedule"]["start_positions_without_restart"]}
                                  for n, r in report["runs"].items()}}, indent=1))
    problems = [n for n, r in report["runs"].items() if r["mismatches"] or r["missed_video_interrupts"]
                or r["schedule"]["phase_changes_off_their_limit"] or r["schedule"]["counter_advanced_while_frightened"]
                or r["schedule"]["start_positions_without_restart"]]
    if problems or not total["match"] or max(interrupts) >= CLOCK_CYCLES_PER_FRAME:
        raise SystemExit(f"FAILED: {problems}")


if __name__ == "__main__":
    main()
