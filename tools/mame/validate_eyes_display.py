#!/usr/bin/env python3
"""Check directional-eyes step 2 in MAME (docs/design/DIRECTIONAL_GHOST_EYES.md).

Runs tools/mame/eyes_display_check.lua, read-only, on:
- 600 seconds of attract mode on this build and on the previous step's build: in every frame the
  128-byte sprite table may differ only in sprite 4's pattern byte (the title Baby's mouth frame,
  whose timing shifts with a few cycles in the table copy), and the screenshots must be
  pixel-identical. The same comparison with the maze-pack base is reported, not
  required: step 1's loader shifts the title Baby's mouth frame by one frame at times;
- 60,000 frames of automatic play (the 0026 player): several games, game overs and attract.
Requires during games: a ghost never shows a borrowed slot that lacks its eye art, a
frightened ghost never shows a body, ghosts show only known patterns, and while a ghost
is moving its body never disagrees with its direction for more than 4 frames (the selector
runs on every fourth video interrupt). Runs where the game holds the ghosts still (READY,
death) are reported separately. Then runs the Prompt 0032 AI suite on the build.
Step 5 (a build whose listing has FEOUT): the sprite table is sampled at the end of the
display step, and each ghost must show exactly what the flicker rules give from the game's
logical pattern and color (eyes_display_check.lua, EYES_FLICKER). Its hooks add cycles to
every sprite-table access, so in attract only the title Baby's sprites (4-7) may differ from
the previous step, in timing; the screenshots are reported, not required to match.
Step 6 (a listing with COMPOSE): sampled at the same point; sprites 0-13 must be exactly what
the eyes-sprite rules give from the shadow; eyes sprites losing lines to four sprites before
them on a line are counted, not limited.
Report: artifacts/analysis/<build>/eyes_display_report.json."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_eyes_load import BUILDS, ROOT, ai_suite, mame  # noqa: E402

SCRIPT = "tools/mame/eyes_display_check.lua"
SHOTS = [1500, 2100, 4900, 6000, 9000, 14000, 20000, 30000]
KNOWN = {"0C", "54", "58", "5C", "64", "6C", "78", "80", "F4", "F8", "D0", "D4", "D8", "DC", "E0", "E4", "E8", "EC", "F0"}
MOVING_LIMIT = 4


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("build", nargs="?", type=Path)
    parser.add_argument("--skip-ai", action="store_true")
    parser.add_argument("--previous", type=Path, default=BUILDS / "directional-eyes-build-01_2026-12-18_1139",
                        help="build whose attract must match frame for frame (step 3: use step 2)")
    args = parser.parse_args()
    build = (args.build or sorted(BUILDS.glob("directional-eyes-build-*"))[-1]).resolve()
    audit = json.loads((build / "build_audit.json").read_text())
    base = BUILDS / audit["base_build"]
    slots = audit["eyes"]["slots"]
    env = {"EYES_SLOTS": ",".join(name.lstrip("$") for name in slots), "EYES_ART": "".join(slots.values()),
           "EYES_LOOKAHEAD": "1" if audit["eyes"].get("decision_entries") else "0",
           "EYES_RETURNING": "1" if "$5C" in slots else "0",
           **({"EYES_PLAN_HIT": audit["eyes"]["decision_entries"]["NHIT"].lstrip("$")}
              if "NHIT" in audit["eyes"].get("decision_entries", {}) else {})}
    # Step 5: the checker samples the sprite table at the end of the display step (FEOUT).
    found = re.search(r"^([0-9A-F]{4}) .*\]\s+FEOUT\s", (build / "eyes.lst").read_text(), re.M) \
        if (build / "eyes.lst").exists() else None
    # Step 6 (its listing has COMPOSE): the same sampling point, with the eyes-sprite rules.
    sprites = found and re.search(r"\]\s+COMPOSE\s", (build / "eyes.lst").read_text(), re.M)
    if found:
        env["EYES_SPRITES" if sprites else "EYES_FLICKER"] = found.group(1)
    # Step 7 (its listing has CROWDCK): the swap order, and PUTALL's range for the direct-write count.
    listing = (build / "eyes.lst").read_text() if (build / "eyes.lst").exists() else ""
    put = re.search(r"^([0-9A-F]{4}) .*\]\s+PUTALL\s", listing, re.M)
    crowd = re.search(r"^([0-9A-F]{4}) .*\]\s+CROWDCK\s", listing, re.M)
    if found and sprites and put and crowd:
        env["EYES_SWAP"] = "1"
        env["EYES_PUT"] = f"{put.group(1)}-{int(crowd.group(1), 16) - 1:04X}"
    # Step 8 (a listing with PUTROT): the rotated eyes; PUTALL runs to FTAB.
    ftab = re.search(r"^([0-9A-F]{4}) .*\s+FTAB\s+fcb", listing, re.M)
    if found and sprites and put and re.search(r"\]\s+PUTROT\s", listing):
        env["EYES_ROTATE"] = "1"
        env["EYES_PUT"] = f"{put.group(1)}-{int(ftab.group(1), 16) - 1:04X}"
    report = {"build": build.name, "base_build": base.name, "previous_build": args.previous.resolve().name}
    with tempfile.TemporaryDirectory(prefix="eyes-display-") as directory:
        work = Path(directory)
        for label, roms in (("attract", build / "mame-roms"), ("attract-previous", args.previous.resolve() / "mame-roms"),
                            ("attract-base", base / "mame-roms")):
            (work / label).mkdir()
            own = {k: v for k, v in env.items() if k not in ("EYES_FLICKER", "EYES_SPRITES", "EYES_SWAP", "EYES_ROTATE", "EYES_PUT") or label == "attract"}
            mame(roms, work / label, {**own, "EYES_OUT": str(work / label / "r.json"),
                                      "EYES_SAT_LOG": str(work / label / "sat.txt"),
                                      "EYES_SHOTS": ",".join(map(str, SHOTS))}, 600, SCRIPT)
            report[label] = json.loads((work / label / "r.json").read_text())
        mine = (work / "attract" / "sat.txt").read_text().splitlines()
        for other, key in (("attract-previous", "attract_sprite_table"), ("attract-base", "attract_sprite_table_vs_base")):
            theirs = (work / other / "sat.txt").read_text().splitlines()
            differing = [a.split()[0] for a, b in zip(mine, theirs) if a != b]
            # Which sprite-table bytes differ. A few extra cycles in the table copy shift when the
            # title Baby's mouth frame (sprite 4's pattern byte) changes; nothing else may differ.
            fields = {}
            for a, b in zip(mine, theirs):
                if a != b:
                    x, y = bytes.fromhex(a.split()[1]), bytes.fromhex(b.split()[1])
                    for i in range(128):
                        if x[i] != y[i]:
                            name = f"sprite {i // 4} {('Y', 'X', 'pattern', 'color')[i % 4]}"
                            fields[name] = fields.get(name, 0) + 1
            report[key] = {"compared_with": other, "frames": len(mine), "other_frames": len(theirs),
                           "frames_differing": len(differing), "first_differing": differing[:5], "bytes_differing": fields}
        report["attract_screens_identical"] = {
            str(f): (work / "attract" / f"r.json.{f}.png").read_bytes() == (work / "attract-previous" / f"r.json.{f}.png").read_bytes()
            for f in SHOTS}
        report["attract_screens_identical_vs_base"] = {
            str(f): (work / "attract" / f"r.json.{f}.png").read_bytes() == (work / "attract-base" / f"r.json.{f}.png").read_bytes()
            for f in SHOTS}
        (work / "play" / "player").mkdir(parents=True)
        mame(build / "mame-roms", work / "play", {**env, "EYES_OUT": str(work / "play" / "r.json"),
             "EYES_RUN_LOG": str(work / "play" / "runs.txt"),
             "CENSUS_PLAYER": str(ROOT / "tools/mame/bpdx0026_ghost_colors.lua"),
             "BPDX_CAPTURE_DIR": str(work / "play" / "player"), "BPDX_FRAMES": "60000"}, None, SCRIPT)
        report["play"] = json.loads((work / "play" / "r.json").read_text())
        report["play_long_runs"] = (work / "play" / "runs.txt").read_text().splitlines()
    if not args.skip_ai:
        found = ai_suite(build, audit)
        report["ai_suite_report"] = found
        for name in found:
            data = json.loads((ROOT / name).read_text())
            if "totals" in data:
                report["ai_suite"] = {"totals": data["totals"], "cycles": data["cycles"]}
    play, attract = report["play"], report["attract"]
    table = report["attract_sprite_table"]
    checks = {
        **({"attract_sprite_table_same_but_mouth_timing": table["frames"] == table["other_frames"]
            and set(table["bytes_differing"]) <= {"sprite 4 pattern"},
            "attract_screens_identical": all(report["attract_screens_identical"].values())}
           if "EYES_FLICKER" not in env and "EYES_SPRITES" not in env else
           # Step 5's READ/WRITE hooks add a few cycles to every call, which shifts the title
           # Baby's flight (sprites 4-7) by up to a few frames; everything else must match.
           {"attract_sprite_table_same_but_title_baby_timing": table["frames"] == table["other_frames"]
            and all(name.split()[1] in ("4", "5", "6", "7") for name in table["bytes_differing"])}),
        "attract_no_ghost_slot": attract["ghost_slot_in_attract"] == 0 and play["ghost_slot_in_attract"] == 0,
        "no_slot_shown_without_art": play["slot_shown_without_art"] == 0,
        "frightened_never_body": play["frightened_with_body"] == 0,
        "only_known_patterns": set(play["patterns"]) <= KNOWN,
        "moving_lag_within_limit": play["longest_moving_mismatch"] <= MOVING_LIMIT,
        "plan_uses_valid": play.get("plan_uses_bad", 0) == 0 and (play.get("plan_uses", 0) > 0) == ("EYES_PLAN_HIT" in env),
        "directions_seen": all(play["by_group"].get(g, 0) > 0 for g in ("left", "right", "down", "up", "frightened")),
        **({"returning_eyes_directions_seen": all(play["by_group"].get(f"eyes {d}", 0) > 0 for d in ("left", "right", "down", "up"))}
           if "$5C" in slots else {}),
        **({"flicker_shown_as_planned": play["flicker_wrong"] == 0 and play["plain_wrong"] == 0
            and play["flicker_body_frames"] > 0 and play["flicker_eyes_frames"] > 0} if "EYES_FLICKER" in env else {}),
        **({"sprites_shown_as_planned": play["sprites_wrong"] == 0 and play["eyes_sprites_shown"] > 0}
           if "EYES_SPRITES" in env else {}),
        # The fruit's direct color stores must land in the sprite table, and the fruit must be seen
        # (build 13 failed both: its WRITE left the VDP address elsewhere).
        "fruit_color_stores_reach_the_table": play["fruit_direct_elsewhere"] == 0 and play["fruit_direct_in_table"] > 0,
        "fruit_shown": play["fruit_frames"] > 0,
        **({"rotate_no_unknown_direct_writes": play["unknown_direct_writes"] == 0,
            # Bodies (0-3) come first; Baby (4) is cut only by four bodies, as in the original order.
            "rotate_bodies_never_cut": "rotate body" not in play["lines_cut"]}
           if "EYES_ROTATE" in env else {}),
        **({"swap_as_planned": play["swap_order_wrong"] == 0 and play["crowd_wrong"] == 0
            and play["swap_frames"] > 0 and play["unknown_direct_writes"] == 0} if "EYES_SWAP" in env else {}),
    }
    if "ai_suite" in report:
        checks["ai_suite_no_mismatch"] = report["ai_suite"]["totals"]["mismatch"] == 0
        # Commits outside the checked paths (setup, house, tunnels, frightened, eyes) should stay
        # near the previous step's count; a jump means ghosts took a path they should not.
        previous = ROOT / "artifacts/analysis" / args.previous.resolve().name / "namco_validation.json"
        if previous.exists():
            before = json.loads(previous.read_text())["totals"].get("other", 0)
            now = report["ai_suite"]["totals"].get("other", 0)
            report["ai_suite"]["other_vs_previous"] = [now, before]
            checks["ai_suite_other_paths_near_previous"] = now <= 1.5 * before + 50
    report["checks"] = checks
    report["passed"] = all(checks.values())
    out = ROOT / "artifacts/analysis" / build.name
    out.mkdir(parents=True, exist_ok=True)
    (out / "eyes_display_report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    print("PASSED" if report["passed"] else "FAILED", "-", out / "eyes_display_report.json")
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
