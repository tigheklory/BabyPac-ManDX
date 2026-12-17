#!/usr/bin/env python3
"""Facts the live-trace launcher needs about a Namco AI build, from the repository's records.

    python3 tools/ai/namco_build_info.py BUILD

Prints two lines: the MAME archive SHA-256 recorded for BUILD in BUILD_HISTORY.md, and the
ghost names of actor slots 0-3 (comma-separated) from the build's own listing. Exits non-zero
if the build is unknown or its listing does not place the traced routines at the addresses
tools/mame/namco_live_trace.lua taps.
"""

from __future__ import annotations

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/ai"))
import baby_namco  # noqa: E402

TAPPED = {"NAMCO": 0xAC38, "CHOOSE": 0xB467, "CHEND": 0xB16E, "TARGET": 0xB8EA, "FRAME": 0xB995,
          "REVERSE": 0xACE5, "SYNTH": 0xB05F, "DIST": 0xB104, "AHEAD": 0xB847, "TILEOF": 0xAD8A}


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    build = sys.argv[1]
    folder = ROOT / "artifacts/semantic/experiments" / build
    archive = None
    for line in (ROOT / "BUILD_HISTORY.md").read_text().splitlines():
        cells = [c.strip().strip("`") for c in line.split("|")]
        if len(cells) > 5 and cells[2] == build:
            archive = cells[5]
    if not archive or not re.fullmatch(r"[0-9a-f]{64}", archive):
        print(f"{build} is not recorded in BUILD_HISTORY.md", file=sys.stderr)
        return 4
    listing = (folder / "namco_ai.lst").read_text() if (folder / "namco_ai.lst").exists() else ""
    for label, address in TAPPED.items():
        if not re.search(rf"^{address:04X} .*\s{label}\s", listing, re.M):
            print(f"{build} does not place {label} at ${address:04X}; the trace would read the wrong code",
                  file=sys.stderr)
            return 5
    slots = baby_namco.slots_for_build(folder)
    print(archive)
    print(",".join(baby_namco.NAME[slots[g]] for g in range(4)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
