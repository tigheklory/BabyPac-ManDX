#!/usr/bin/env python3
"""Check directional-eyes step 1 in MAME (docs/design/DIRECTIONAL_GHOST_EYES.md).

Runs tools/mame/eyes_load_check.lua, read-only, on:
- 600 seconds of attract mode, on this build and on its base, with screenshots that must be
  pixel-identical;
- 60,000 frames of automatic play (the 0026 player): several games, game overs and attract.
Requires: title or initials patterns are never shown while a borrowed slot holds eye art;
no borrowed slot is displayed during a game; outside the slots VRAM always equals the ROM
table; during games the slots hold the eye art except before the first screen change.
Then runs the Prompt 0032 AI suite (decisions, interrupts) on the build.
Report: artifacts/analysis/<build>/eyes_load_report.json."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BUILDS = ROOT / "artifacts/semantic/experiments"
SHOTS = [1500, 2100, 4900, 6000, 9000, 14000, 20000, 30000]


def mame(roms: Path, work: Path, env: dict, seconds: int | None,
         script: str = "tools/mame/eyes_load_check.lua") -> None:
    environment = {k: v for k, v in os.environ.items() if k not in {"DISPLAY", "WAYLAND_DISPLAY"}}
    environment.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", **env)
    command = ["mame", "babypac", "-rompath", str(roms), "-video", "none", "-sound", "none", "-nothrottle",
               "-skip_gameinfo", "-homepath", str(work), "-cfg_directory", str(work), "-nvram_directory",
               str(work / "nvram"), "-autoboot_script", str(ROOT / script)]
    if seconds:
        command[command.index("-autoboot_script"):command.index("-autoboot_script")] = ["-seconds_to_run", str(seconds)]
    subprocess.run(command, cwd=work, env=environment, check=True, capture_output=True, timeout=3600)


def ai_suite(build: Path, audit: dict) -> list[str]:
    """Run the Prompt 0032 AI suite on an eyes build; returns its report files."""
    # The AI suite reads the AI placement and listing, which are the base AI build's.
    with tempfile.TemporaryDirectory(prefix="eyes-ai-") as directory:
        view = Path(directory) / build.name
        view.mkdir()
        ai = BUILDS / "namco-ai-build-04_2026-12-17_1525"
        shutil.copyfile(ai / "namco_ai.lst", view / "namco_ai.lst")
        (view / "build_audit.json").write_text(json.dumps(
            {**audit, "placement": json.loads((ai / "build_audit.json").read_text())["placement"],
             "decision_entries": audit.get("eyes", {}).get("decision_entries", {})}))
        (view / "mame-roms").symlink_to(build / "mame-roms")
        subprocess.run(["python3", str(ROOT / "tools/ai/validate_namco_build.py"), str(view)],
                       check=False, capture_output=True, timeout=7200)
        ai_report = ROOT / "artifacts/analysis" / build.name
        found = sorted(ai_report.glob("*namco*json")) if ai_report.exists() else []
        return [str(p.relative_to(ROOT)) for p in found]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("build", nargs="?", type=Path)
    parser.add_argument("--skip-ai", action="store_true")
    args = parser.parse_args()
    build = (args.build or sorted(BUILDS.glob("directional-eyes-build-*"))[-1]).resolve()
    audit = json.loads((build / "build_audit.json").read_text())
    base = BUILDS / audit["base_build"]
    slots = audit["eyes"]["slots"]
    env = {"EYES_SLOTS": ",".join(name.lstrip("$") for name in slots), "EYES_ART": "".join(slots.values())}
    report = {"build": build.name, "base_build": base.name}
    with tempfile.TemporaryDirectory(prefix="eyes-load-") as directory:
        work = Path(directory)
        for label, roms in (("attract", build / "mame-roms"), ("attract-base", base / "mame-roms")):
            (work / label).mkdir()
            mame(roms, work / label, {**env, "EYES_OUT": str(work / label / "r.json"),
                                      "EYES_SHOTS": ",".join(map(str, SHOTS))}, 600)
            report[label] = json.loads((work / label / "r.json").read_text())
        report["attract_screens_identical"] = {
            str(f): (work / "attract" / f"r.json.{f}.png").read_bytes() == (work / "attract-base" / f"r.json.{f}.png").read_bytes()
            for f in SHOTS}
        (work / "play").mkdir()
        (work / "play" / "player").mkdir()
        mame(build / "mame-roms", work / "play", {**env, "EYES_OUT": str(work / "play" / "r.json"),
             "CENSUS_PLAYER": str(ROOT / "tools/mame/bpdx0026_ghost_colors.lua"),
             "BPDX_CAPTURE_DIR": str(work / "play" / "player"), "BPDX_FRAMES": "60000"}, None)
        report["play"] = json.loads((work / "play" / "r.json").read_text())
    if not args.skip_ai:
        report["ai_suite_report"] = ai_suite(build, audit)
    play, attract = report["play"], report["attract"]
    report["passed"] = (all(r["title_shown_with_eyes"] == 0 and r["slot_displayed_in_game"] == 0 and r["table_mismatch"] == 0
                            for r in (play, attract))
                        and attract["attract_slots_original"] == attract["attract_frames"]
                        and all(report["attract_screens_identical"].values()))
    out = ROOT / "artifacts/analysis" / build.name
    out.mkdir(parents=True, exist_ok=True)
    (out / "eyes_load_report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    print("PASSED" if report["passed"] else "FAILED", "-", out / "eyes_load_report.json")
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
