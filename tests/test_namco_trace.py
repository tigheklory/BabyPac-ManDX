"""Prompt 0034: the live-trace analyser flags implementation differences and accepts
decisions that follow the Namco rules. Synthetic traces only; no emulator needed."""

import atexit
import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools/ai")]
import analyze_namco_trace as analyze  # noqa: E402

HEADER = ("frame,time,hook,irq,level,maze,player,pdir,py,px,cnt,phase,rev,fr,eyes,"
          "g0dir,g0node,g0y,g0x,g0color,g1dir,g1node,g1y,g1x,g1color,"
          "g2dir,g2node,g2y,g2x,g2color,g3dir,g3node,g3y,g3x,g3color,joy\n")

GHOSTS = [{"dir": 0x10, "node": 66, "y": 77, "x": 90, "color": 8},
          {"dir": 0x20, "node": 20, "y": 150, "x": 200, "color": 10},
          {"dir": 0x40, "node": 21, "y": 40, "x": 60, "color": 13},
          {"dir": 0x80, "node": 22, "y": 120, "x": 100, "color": 7}]
PLAYER = {"dir": 0x40, "y": 99, "x": 192}   # tile (10, 21); Binky at (13, 8)

# Binky chasing, moving right: reversal L excluded, D closer than R or U.
BINKY = {"ev": "decision", "frame": 10, "time": 1.0, "ghost": 0, "ghost_check": 0, "chase": True, "phase": 1,
         "branch": ["chase phase", "Binky: player tile"], "record": GHOSTS[0], "ghosts": GHOSTS,
         "player": PLAYER, "ghost_tile": [13, 8], "target": [10, 21], "reverse_dir": 0x20,
         "candidates": [{"dir": "R", "open": True, "node": 60, "next_tile": [14, 8], "d2": 185},
                        {"dir": "D", "open": True, "node": 61, "next_tile": [13, 9], "d2": 153},
                        {"dir": "L", "excluded_reverse": True},
                        {"dir": "U", "open": True, "node": 62, "next_tile": [13, 7], "d2": 205}],
         "chosen_dir": "D", "chosen_node": 61, "commit": {"node": 61}, "commit_status": "committed"}


def trace(decisions, frames=""):
    folder = Path(tempfile.mkdtemp())
    atexit.register(shutil.rmtree, folder, True)
    (folder / "events.jsonl").write_text("".join(json.dumps(d) + "\n" for d in decisions))
    (folder / "frames.csv").write_text(HEADER + frames)
    return folder


class Analyser(unittest.TestCase):
    def test_a_correct_decision_has_no_differences(self):
        report = analyze.analyse(trace([BINKY]), 8)
        self.assertEqual(report["problem count"], 0, report["problems"])
        self.assertEqual(report["per_ghost"]["Binky"]["chase target = player tile"], 1)

    def test_a_wrong_choice_is_reported(self):
        d = copy.deepcopy(BINKY)
        d["chosen_dir"] = "R"
        self.assertTrue(any("Namco's rule gives D" in p for p in analyze.analyse(trace([d]), 8)["problems"]))

    def test_a_tie_goes_to_the_later_direction(self):
        d = copy.deepcopy(BINKY)
        d["candidates"][3] = {"dir": "U", "open": True, "node": 62, "next_tile": [13, 7], "d2": 153}
        d["target"] = [13, 8]
        for c in d["candidates"]:
            if "next_tile" in c:
                c["d2"] = (c["next_tile"][0] - 13) ** 2 + (c["next_tile"][1] - 8) ** 2
        d["chosen_dir"] = "U"
        report = analyze.analyse(trace([d]), 8)
        self.assertFalse(any("Namco's rule" in p for p in report["problems"]), report["problems"])

    def test_a_wrong_target_or_borrowed_personality_is_reported(self):
        d = copy.deepcopy(BINKY)
        d["target"] = [21, -3]
        self.assertTrue(any("intended [10, 21]" in p for p in analyze.analyse(trace([d]), 8)["problems"]))
        d = copy.deepcopy(BINKY)
        d["branch"] = ["chase phase", "Sly: distance check"]
        problems = analyze.analyse(trace([d]), 8)["problems"]
        self.assertTrue(any("took Sly's branch" in p for p in problems))

    def test_sly_threshold_is_checked_against_ram(self):
        sly = copy.deepcopy(BINKY)
        sly.update(ghost=1, ghost_check=1, record=GHOSTS[1], branch=["chase phase", "Sly: distance check"],
                   sly_d2=10)
        problems = analyze.analyse(trace([sly]), 8)["problems"]
        self.assertTrue(any("Sly d2 10 but RAM gives" in p for p in problems))

    def test_an_opposite_direction_byte_is_flagged_as_inversion(self):
        rows = []
        for f in range(1, 40):
            y = 100 + f   # moving to native Y+ while the byte says $10 (col+, Y-)
            rows.append(f"{f},{f / 60:.4f},1,{f},1,1,1,16,99,192,{f},0,0,0,0,"
                        f"16,66,{y},90,8,32,20,150,200,10,64,21,40,60,13,128,22,120,100,7,\n")
        report = analyze.analyse(trace([], "".join(rows)), 8)
        self.assertIn("Binky", report["coordinate inversion suspected"])


if __name__ == "__main__":
    unittest.main()
