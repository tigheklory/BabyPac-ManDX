#!/usr/bin/env python3
"""Check a packed-maze build in MAME against its base build (docs/design/MAZE_PACKING.md).

1. All 16 levels, plus closed and earned states of levels 1-3: the complete 16 KiB of video
   memory, dumped while the maze is shown, must be byte-identical to the base build.
2. The recorded 0026 game: sprites and colors, pinball-board messages (PIA), sound, game RAM
   and NVRAM must match the base build frame for frame.
Captures are temporary; the report goes to artifacts/analysis/<build>/maze_pack_report.json."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile

import validate_maze_artwork as mazes

ROOT = mazes.ROOT
BUILDS = ROOT / "artifacts/semantic/experiments"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("build", nargs="?", type=Path, help="build directory; the newest maze-pack build by default")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    build = args.build or sorted(BUILDS.glob("maze-pack-build-*"))[-1]
    audit = json.loads((build / "build_audit.json").read_text())
    base = BUILDS / audit["base_build"]
    cases = [(level, "") for level in range(1, 17)] + [(level, state) for level in (1, 2, 3) for state in ("closed", "earned")]
    report = {"build": build.name, "base_build": base.name, "vram": {}, "replay": None}
    with tempfile.TemporaryDirectory(prefix="maze-pack-") as work:
        work = Path(work)

        def one(case):
            level, state = case
            name = f"{level}-{state or 'normal'}"
            dumps = []
            for label, roms in (("base", base / "mame-roms"), ("packed", build / "mame-roms")):
                (work / label).mkdir(exist_ok=True)
                stem = mazes.capture(roms, level, state, work / label)
                dumps.append(stem.with_suffix(".vram").read_bytes())
            differ = [i for i in range(min(map(len, dumps))) if dumps[0][i] != dumps[1][i]]
            return name, {"bytes": len(dumps[0]), "identical": dumps[0] == dumps[1] and len(dumps[0]) == 16384,
                          "differing_addresses": [f"0x{i:04X}" for i in differ[:16]]}

        with ThreadPoolExecutor(args.jobs) as pool:
            for name, result in pool.map(one, cases):
                report["vram"][name] = result
                print(name, "identical" if result["identical"] else f"DIFFERS {result['differing_addresses']}", flush=True)
        report["replay"] = mazes.check_replay(base / "mame-roms", build / "mame-roms", work)
    report["passed"] = all(r["identical"] for r in report["vram"].values()) and all(report["replay"]["identical"].values())
    out = ROOT / "artifacts/analysis" / build.name
    out.mkdir(parents=True, exist_ok=True)
    (out / "maze_pack_report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report["replay"], indent=2))
    print("PASSED" if report["passed"] else "FAILED", "-", out / "maze_pack_report.json")
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
