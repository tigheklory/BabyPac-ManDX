#!/usr/bin/env python3
"""MAME checks for Prompt 0032.

eyes      The shared eyes routine alone must replay the recorded 0026 game like the base
          build: every player and ghost record and sprite byte identical in every frame,
          video memory, sound-board output, sprite color writes and NVRAM identical. The
          added cycles may shift other RAM by a frame and swap neighboring MPU messages,
          judged with the Prompt 0030 rules: no lasting RAM difference, no lost message.
Other checks live in validate_namco_runtime.py. Captures are temporary."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/mame"), str(ROOT / "tools/ai")]
import validate_0026 as replay  # noqa: E402
import validate_0030 as timing  # noqa: E402

BASE = ROOT / "artifacts/semantic/experiments/maze-artwork-build-02/mame-roms"
STACK = 0x380


def eyes(build: Path) -> dict:
    with tempfile.TemporaryDirectory(prefix="bpdx0032-") as directory:
        work = Path(directory)
        inputs = replay.REPORT / "inputs.txt"
        before = replay.capture("before", BASE, work, inputs)
        after = replay.capture("after", build / "mame-roms", work, inputs)
        left, right = ((item / "states.bin").read_bytes() for item in (before, after))
        actors = sum(left[f * replay.STATE + 4:f * replay.STATE + 0x25] != right[f * replay.STATE + 4:f * replay.STATE + 0x25]
                     for f in range(replay.FRAMES))
        eyes_frames = sum(1 for f in range(replay.FRAMES) if left[f * replay.STATE + 0x12] & 0xF0)
        result = timing.compare(before, after)
        result.pop("ghost_frames_by_state", None)
        result.pop("patterns_used_by_other_sprites", None)
        result["frames_where_a_player_or_ghost_record_differs"] = actors
        result["video_memory_samples_identical"] = replay.digest(before / "vram.bin") == replay.digest(after / "vram.bin")
        result["frames_with_a_ghost_returning_as_eyes"] = eyes_frames
    return {"build": build.name, **result}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("check", choices=("eyes",))
    parser.add_argument("build", type=Path, nargs="?", help="an eyes-only build; made in a temporary folder if omitted")
    args = parser.parse_args()
    if args.build:
        report = eyes(args.build.resolve())
    else:
        import build_namco_ai as builder
        with tempfile.TemporaryDirectory(prefix="bpdx0032-eyes-") as directory:
            built = builder.build(Path(directory), eyes_only=True)
            report = eyes(Path(built["output_directory"]))
    print(json.dumps(report, indent=2))
    out = ROOT / "artifacts/analysis/0032-namco-ai"
    out.mkdir(parents=True, exist_ok=True)
    (out / "eyes_equivalence.json").write_text(json.dumps(report, indent=2) + "\n")
    for key in ("sound_board_output_identical", "sprite_color_writes_identical", "nvram_identical",
                "video_memory_samples_identical"):
        replay.require(report[key], key)
    replay.require(not report["problem_count"], "a lasting difference or lost message")
    replay.require(not report["frames_where_a_player_or_ghost_record_differs"], "movement changed")
    replay.require(report["frames_with_a_ghost_returning_as_eyes"] > 0, "the replay never exercised eyes")


if __name__ == "__main__":
    main()
