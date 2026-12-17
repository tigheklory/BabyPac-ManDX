#!/usr/bin/env python3
"""Prompt 0034: analyse a live ghost-AI trace recorded by tools/mame/namco_live_trace.lua.

    python3 tools/ai/analyze_namco_trace.py <trace folder> [--window SECONDS]

Reads events.jsonl and frames.csv and never changes them. Writes analysis.json and
analysis.md beside them and prints the report.

What is compared with what:
- "Actual" values are the MC6809 results the trace read from registers and stack at the
  AI's own instructions (targets, distances, candidates, branches, choices, commits).
- "Intended" values are recomputed here from the RAM state captured when each decision
  started: tiles with the documented 0032 conversion, targets with the verified 0032 Baby
  reference (tools/ai/baby_namco.py, which reuses the Namco model that matched 1,433
  original Pac-Man decisions), and Namco's direction rule.
A mismatch points at our implementation (or at a wrong expectation); a match means the
movement is what the Namco rules as adapted for Baby Pac-Man produce.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baby_namco  # noqa: E402

BRANCH = {"Binky": "Binky: player tile", "Sly": "Sly: distance check", "Pippy": "Pippy: 4 ahead",
          "Dinky": "Dinky: 2 ahead x2 - Binky"}
COLOR = {"Binky": 8, "Sly": 10, "Pippy": 13, "Dinky": 7}  # 0026 colors, which follow the ghost
NAMCO_NAME = {"Binky": "blinky", "Sly": "clyde", "Pippy": "pinky", "Dinky": "inky"}
# Slot -> name. namco-ai-build-01 (Prompt 0032) uses these; a session records its own build's.
NAMES = ["Binky", "Sly", "Pippy", "Dinky"]
PERSONALITY = {g: BRANCH[n] for g, n in enumerate(NAMES)}
EXPECTED_COLOR = {g: COLOR[n] for g, n in enumerate(NAMES)}
SLOTS = {g: NAMCO_NAME[n] for g, n in enumerate(NAMES)}


def configure(names: list[str]) -> None:
    """Use a session's slot assignment for every check."""
    global NAMES, PERSONALITY, EXPECTED_COLOR, SLOTS
    NAMES = list(names)
    PERSONALITY = {g: BRANCH[n] for g, n in enumerate(NAMES)}
    EXPECTED_COLOR = {g: COLOR[n] for g, n in enumerate(NAMES)}
    SLOTS = {g: NAMCO_NAME[n] for g, n in enumerate(NAMES)}
COLOR_NAMES = ["transparent", "black", "medium green", "light green", "dark blue", "light blue",
               "dark red", "cyan", "medium red", "light red", "dark yellow", "light yellow",
               "dark green", "magenta", "gray", "white"]
DIRS = {"R": 0x10, "D": 0x40, "L": 0x20, "U": 0x80}
STEP = {"R": (1, 0), "D": (0, 1), "L": (-1, 0), "U": (0, -1)}  # (col, row), DIRTAB
ORDER = ["R", "D", "L", "U"]
LIMITS = {1: [7, 27, 34, 54, 59, 79, 84], 2: [7, 27, 34, 54, 59], 5: [5, 25, 30, 50, 55]}


def tile(y: int, x: int) -> tuple[int, int]:
    return (184 - y) >> 3, (x - 24) >> 3


def limits(level: int) -> list[int]:
    return [s * 60 for s in (LIMITS[1] if level <= 1 else LIMITS[2] if level <= 4 else LIMITS[5])]


def ram_image(d: dict) -> bytes:
    ram = bytearray(0x40)
    p = d["player"]
    ram[0x04], ram[0x06], ram[0x07] = p["dir"], p["y"], p["x"]
    for g, r in enumerate(d["ghosts"]):
        base = 0x15 + 4 * g
        ram[base:base + 4] = bytes([r["dir"], r["node"], r["y"], r["x"]])
    return bytes(ram)


def intended_choice(d: dict) -> tuple[str | None, list[str]]:
    """Namco's rule on the candidates the MC6809 saw: R, D, L, U; skip the reversal and closed
    ways; smallest squared distance; a later direction wins ties; reversal only at a dead end."""
    problems = []
    target, here = tuple(d["target"]), tuple(d["ghost_tile"])
    reverse = {v: k for k, v in DIRS.items()}.get(d.get("reverse_dir"))
    open_ways = {}
    for c in d["candidates"]:
        if c.get("open"):
            open_ways[c["dir"]] = c
    for c in d["candidates"]:
        if "next_tile" in c:
            want = (here[0] + STEP[c["dir"]][0], here[1] + STEP[c["dir"]][1])
            if tuple(c["next_tile"]) != want:
                problems.append(f"{c['dir']}: next tile {c['next_tile']} but tile + step is {list(want)}")
            d2 = (c["next_tile"][0] - target[0]) ** 2 + (c["next_tile"][1] - target[1]) ** 2
            if d2 != c.get("d2"):
                problems.append(f"{c['dir']}: MC6809 distance {c.get('d2')} but recomputed {d2}")
    for allow_reverse in (False, True):
        best, best_d = None, None
        for way in ORDER:
            if way == reverse and not allow_reverse:
                continue
            c = open_ways.get(way)
            if c is None or "next_tile" not in c:
                continue
            d2 = (c["next_tile"][0] - target[0]) ** 2 + (c["next_tile"][1] - target[1]) ** 2
            if best_d is None or d2 <= best_d:
                best, best_d = way, d2
        if best is not None:
            return best, problems
    return None, problems


def load(folder: Path):
    events = [json.loads(line) for line in (folder / "events.jsonl").read_text().splitlines() if line.strip()]
    with (folder / "frames.csv").open() as f:
        frames = [{k: (v if k == "joy" else float(v) if k == "time" else int(v)) for k, v in row.items()}
                  for row in csv.DictReader(f) if row.get("frame", "").isdigit()]
    return events, frames


def analyse(folder: Path, window: float) -> dict:
    events, frames = load(folder)
    by_frame = {f["frame"]: f for f in frames}
    decisions = [e for e in events if e["ev"] == "decision"]
    out: dict = {"trace": str(folder), "events": dict(Counter(e["ev"] for e in events)),
                 "frames": len(frames), "decisions": len(decisions)}
    session = folder / "session.json"
    names = ["Binky", "Sly", "Pippy", "Dinky"]
    if session.exists():
        out["session"] = json.loads(session.read_text())
        names = out["session"].get("ghost_names") or names
    configure(names)
    out["ghost slots"] = NAMES

    # 1. Personalities, colors, targets and choices, decision by decision.
    per_ghost = {g: Counter() for g in range(4)}
    colors = {g: Counter() for g in range(4)}
    problems = []
    sly = []
    for d in decisions:
        g = d["ghost"]
        tag = f"frame {d['frame']} {NAMES[g]}"
        colors[g][d["record"]["color"]] += 1
        chase = d["chase"]
        branch = d.get("branch", [])
        per_ghost[g]["chase" if chase else "scatter"] += 1
        if d.get("ghost_check") != g:
            problems.append(f"{tag}: stack ghost {d.get('ghost_check')} differs from entry ghost")
        if chase and PERSONALITY[g] not in branch:
            problems.append(f"{tag}: chase without its own branch ({branch})")
        for other, name in PERSONALITY.items():
            if other != g and name in branch:
                problems.append(f"{tag}: took {NAMES[other]}'s branch")
        if not chase and branch != ["scatter table"]:
            problems.append(f"{tag}: scatter phase but branch {branch}")
        if tuple(d["ghost_tile"]) != tile(d["record"]["y"], d["record"]["x"]):
            problems.append(f"{tag}: MC6809 ghost tile {d['ghost_tile']} but RAM gives {list(tile(d['record']['y'], d['record']['x']))}")
        intended = baby_namco.targets(ram_image(d), chase, SLOTS)[g]
        if tuple(d["target"]) != tuple(intended):
            problems.append(f"{tag}: target {d['target']} but intended {list(intended)}")
        if NAMES[g] == "Binky" and chase:
            p = tile(d["player"]["y"], d["player"]["x"])
            per_ghost[0]["chase target = player tile" if tuple(d["target"]) == p else "chase target != player tile"] += 1
        if NAMES[g] == "Sly" and chase:
            s, p = tile(d["record"]["y"], d["record"]["x"]), tile(d["player"]["y"], d["player"]["x"])
            d2 = (s[0] - p[0]) ** 2 + (s[1] - p[1]) ** 2
            retreat = "Sly: retreat (d2 < 64)" in branch
            sly.append({"frame": d["frame"], "d2_mc6809": d.get("sly_d2"), "d2_ram": d2, "retreat": retreat,
                        "target": d["target"]})
            if d.get("sly_d2") != d2:
                problems.append(f"{tag}: Sly d2 {d.get('sly_d2')} but RAM gives {d2}")
            if retreat != (d.get("sly_d2", 0) < 64):
                problems.append(f"{tag}: Sly branch retreat={retreat} with d2 {d.get('sly_d2')}")
        want, why = intended_choice(d)
        problems += [f"{tag}: {w}" for w in why]
        if want is not None and want != d.get("chosen_dir"):
            problems.append(f"{tag}: chose {d.get('chosen_dir')} but Namco's rule gives {want}")
        commit = d.get("commit") or {}
        if d.get("commit_status") == "committed" and commit.get("node") != d.get("chosen_node"):
            problems.append(f"{tag}: committed node {commit.get('node')} but chose {d.get('chosen_node')}")
    out["per_ghost"] = {NAMES[g]: dict(c) for g, c in per_ghost.items()}
    out["colors_at_decisions"] = {NAMES[g]: {COLOR_NAMES[k]: v for k, v in c.items()} for g, c in colors.items()}
    out["color_problems"] = [f"{NAMES[g]} decided while shown as {COLOR_NAMES[k]} (expected {COLOR_NAMES[EXPECTED_COLOR[g]]})"
                             for g, c in colors.items() for k in c if k != EXPECTED_COLOR[g]]
    out["commit_status"] = dict(Counter(d.get("commit_status", "?") for d in decisions))
    # Bally's commit code can refuse a turn and run the decision again next frame; count how
    # often the repeat chose something else.
    changed = 0
    for g in range(4):
        mine = [d for d in decisions if d["ghost"] == g]
        for a, b in zip(mine, mine[1:]):
            if a.get("commit_status") == "superseded before commit" and a.get("chosen_dir") != b.get("chosen_dir"):
                changed += 1
    out["repeated decisions that changed their choice"] = changed
    near = [s for s in sly if s["d2_mc6809"] is not None and 36 <= s["d2_mc6809"] <= 100]
    out["sly"] = {"chase decisions": len(sly), "retreats": sum(s["retreat"] for s in sly),
                  "near the threshold (36-100)": near[:40]}

    # 2. Coordinate directions: does each direction byte move the sprite the way the tile math
    # assumes ($10 col+ = native Y-, $20 col- = Y+, $40 row+ = X+, $80 row- = X-)? Single
    # contradicting frames are expected where the byte already holds the next turn.
    expect_axis = {0x10: (-1, 0), 0x20: (1, 0), 0x40: (0, 1), 0x80: (0, -1)}  # (dY, dX) signs
    table = defaultdict(Counter)
    for a, b in zip(frames, frames[1:]):
        if b["frame"] != a["frame"] + 1 or not (a["hook"] and b["hook"]):
            continue
        actors = [("player", a["pdir"], a["py"], a["px"], b["py"], b["px"], 1)]
        for g in range(4):
            actors.append((NAMES[g], b[f"g{g}dir"], a[f"g{g}y"], a[f"g{g}x"], b[f"g{g}y"], b[f"g{g}x"], a[f"g{g}node"]))
        for name, way, y0, x0, y1, x1, node in actors:
            if way not in expect_axis or node in (0, 0x2B, 0x2C) or (y0, x0) == (y1, x1) or abs(y1 - y0) + abs(x1 - x0) > 3:
                continue
            got = ((y1 > y0) - (y1 < y0), (x1 > x0) - (x1 < x0))
            want = expect_axis[way]
            opposite = (-want[0], -want[1])
            table[name]["agree" if got == want else "opposite" if got == opposite else "other axis"] += 1
    out["movement_vs_direction"] = {name: {**c, "agree %": round(100 * c["agree"] / max(1, sum(c.values())), 1)}
                                    for name, c in table.items()}
    out["coordinate inversion suspected"] = [name for name, c in table.items() if c["opposite"] > c["agree"]]
    joy = Counter()
    for f in frames:
        if f["hook"] and f["joy"] in DIRS:
            joy["joystick " + f["joy"] + (" = player dir" if f["pdir"] == DIRS[f["joy"]] else " != player dir")] += 1
    out["joystick_vs_player_dir"] = dict(joy)

    # 3. Scheduler.
    sched = {"counted frames": 0, "count anomalies": [], "phase changes": [], "resets": []}
    for a, b in zip(frames, frames[1:]):
        if not (a["hook"] and b["hook"]) or b["frame"] != a["frame"] + 1:
            continue
        if b["phase"] != a["phase"] or b["cnt"] == 0:
            continue
        expect = a["cnt"] + (0 if b["fr"] & 0x0F else 1)
        if b["cnt"] == expect:
            sched["counted frames"] += 1
        elif len(sched["count anomalies"]) < 30:
            sched["count anomalies"].append({"frame": b["frame"], "cnt": [a["cnt"], b["cnt"]], "fr": b["fr"]})
    for e in events:
        if e["ev"] == "phase_advance":
            lim = limits(e["level"])
            ok = e["from"] < len(lim) and e["cnt"] == lim[e["from"]]
            sched["phase changes"].append({"frame": e["frame"], "from": e["from"], "cnt": e["cnt"], "level": e["level"],
                                           "at limit": ok})
    resumes = {e["frame"]: e["after_frames"] for e in events if e["ev"] == "play_resumed"}
    for e in events:
        if e["ev"] != "schedule_reset":
            continue
        before = None
        for f in reversed(frames):
            if f["frame"] < e["frame"] and f["hook"]:
                before = f
                break
        p = e["player"]
        moved = before is not None and (before["py"], before["px"]) != (p["y"], p["x"])
        level_changed = before is not None and (before["level"], before["maze"]) != (e["level"], e["maze"])
        if before is None:
            kind = "game start (first play frame of the trace)"
        elif level_changed:
            kind = "level start"
        elif moved:
            kind = "player put back at start (new life or return to the maze)"
        else:
            kind = "UNEXPECTED: play resumed in place"
        sched["resets"].append({"frame": e["frame"], "time": round(e["time"], 2), "kind": kind,
                                "schedule lost": {"phase": e["phase_before"], "seconds": round(e["cnt_before"] / 60, 2)},
                                "pause frames": resumes.get(e["frame"] + 1, resumes.get(e["frame"])), "binky node": e["binky_node"],
                                "fr": e["fr"], "eyes": e["eyes"]})
    sched["unexpected resets"] = sum(r["kind"].startswith("UNEXPECTED") for r in sched["resets"])
    play = [f for f in frames if f["hook"]]
    sched["play frames by mode"] = dict(Counter("chase" if f["phase"] & 1 else "scatter" for f in play))
    out["scheduler"] = sched

    # 4. Where Binky and Sly spend chase time: distance to the player and to their corners.
    spend = {}
    for g in (NAMES.index("Binky"), NAMES.index("Sly")):
        rows = defaultdict(list)
        for f in play:
            if f[f"g{g}node"] == 0 or (f["fr"] & (0x08 >> g)):
                continue
            t, p = tile(f[f"g{g}y"], f[f"g{g}x"]), tile(f["py"], f["px"])
            mode = "chase" if f["phase"] & 1 else "scatter"
            rows[mode + " tiles to player"].append(((t[0] - p[0]) ** 2 + (t[1] - p[1]) ** 2) ** 0.5)
            c = baby_namco.CORNER[SLOTS[g]]
            rows[mode + " tiles to own corner"].append(((t[0] - c[0]) ** 2 + (t[1] - c[1]) ** 2) ** 0.5)
        spend[NAMES[g]] = {k: round(sum(v) / len(v), 1) for k, v in rows.items() if v}
    out["average distances"] = spend

    # 4b. Order in which the ghosts leave the house after each schedule restart (node 0 -> other).
    restarts = sorted(e["frame"] for e in events if e["ev"] == "schedule_reset")
    exits = []
    for i, start in enumerate(restarts):
        end = restarts[i + 1] if i + 1 < len(restarts) else float("inf")
        seen, order = set(), []
        previous_frame = None
        for f in frames:
            if not (start <= f["frame"] < end):
                continue
            if previous_frame is not None:
                for g in range(4):
                    if previous_frame[f"g{g}node"] == 0 and f[f"g{g}node"] != 0 and g not in seen:
                        seen.add(g)
                        order.append({"ghost": NAMES[g], "frame": f["frame"],
                                      "seconds after restart": round((f["frame"] - start) / 60, 2)})
            previous_frame = f
        exits.append({"restart frame": start, "order": order,
                      "pac-man order": [o["ghost"] for o in order] == ["Binky", "Pippy", "Dinky", "Sly"][:len(order)]})
    out["house exits"] = exits

    # 5. Tighe's markers: every decision in the preceding window, checked.
    marker_reports = []
    for m in (e for e in events if e["ev"] == "marker"):
        recent = [d for d in decisions if m["time"] - window <= d["time"] <= m["time"]]
        tags = {f"frame {d['frame']} {NAMES[d['ghost']]}" for d in recent}
        found = [p for p in problems if any(p.startswith(t + ":") for t in tags)]
        s = m["state"]
        marker_reports.append({
            "marker": m["number"], "frame": m["frame"], "time": round(m["time"], 2),
            "mode": "chase" if s["phase"] & 1 else "scatter", "phase": s["phase"], "phase seconds": round(s["cnt"] / 60, 1),
            "player tile": s["player"]["tile"],
            "ghosts": {NAMES[g]: {"tile": s["ghosts"][g]["tile"], "dir": s["ghosts"][g]["dir"],
                                  "color": COLOR_NAMES[s["ghosts"][g]["color"]], "in house": s["ghosts"][g]["node"] == 0}
                       for g in range(4)},
            "decisions in window": [{"frame": d["frame"], "ghost": NAMES[d["ghost"]], "mode": "chase" if d["chase"] else "scatter",
                                     "branch": d.get("branch"), "target": d["target"], "chose": d.get("chosen_dir"),
                                     "sly d2": d.get("sly_d2")} for d in recent],
            "verdict": ("every decision in the window follows the Namco rules as implemented" if not found
                        else "implementation differences in the window: " + "; ".join(found[:10])),
        })
    out["markers"] = marker_reports
    out["problems"] = problems[:500]
    out["problem count"] = len(problems)
    return out


def markdown(r: dict) -> str:
    lines = [f"# Live ghost-AI trace analysis", "", f"Trace: `{r['trace']}`", "",
             f"Frames {r['frames']}, decisions {r['decisions']}, events {r['events']}", "",
             "## Personalities and colors", ""]
    for name, c in r["per_ghost"].items():
        lines.append(f"- {name}: {c}; colors at decisions {r['colors_at_decisions'][name]}")
    lines += [f"- Color problems: {r['color_problems'] or 'none'}", f"- Commit status: {r['commit_status']}",
              f"- Repeated decisions that changed their choice: {r['repeated decisions that changed their choice']}", "",
              "## Sly's threshold", "", f"{r['sly']['chase decisions']} chase decisions, {r['sly']['retreats']} retreats.", ""]
    for s in r["sly"]["near the threshold (36-100)"][:15]:
        lines.append(f"- frame {s['frame']}: d2 {s['d2_mc6809']} (RAM {s['d2_ram']}), retreat {s['retreat']}, target {s['target']}")
    lines += ["", "## Coordinates", "", f"Direction byte vs sprite motion: {r['movement_vs_direction']}",
              f"Inversion suspected for: {r['coordinate inversion suspected'] or 'none'}",
              f"Joystick vs player direction: {r['joystick_vs_player_dir']}", "", "## Scheduler", ""]
    s = r["scheduler"]
    lines += [f"- Frames counted correctly: {s['counted frames']}; anomalies: {len(s['count anomalies'])}",
              f"- Play frames by mode: {s['play frames by mode']}"]
    for p in s["phase changes"]:
        lines.append(f"- Phase change at frame {p['frame']}: {p['from']}->{p['from'] + 1} at {p['cnt']} frames, level {p['level']}, at limit: {p['at limit']}")
    for x in s["resets"]:
        lines.append(f"- Reset at frame {x['frame']} ({x['time']} s): {x['kind']}; lost phase {x['schedule lost']['phase']} "
                     f"after {x['schedule lost']['seconds']} s; pause {x['pause frames']} frames; Binky node {x['binky node']}")
    lines += [f"- Unexpected resets: {s['unexpected resets']}", "", "## Average distances (tiles, ghosts outside the house, not frightened)", ""]
    for name, v in r["average distances"].items():
        lines.append(f"- {name}: {v}")
    lines += ["", "## House exits after each restart", "", f"Ghost slots 0-3: {r['ghost slots']}", ""]
    for x in r["house exits"]:
        order = ", ".join(f"{o['ghost']} ({o['seconds after restart']} s)" for o in x["order"]) or "none seen"
        lines.append(f"- restart at frame {x['restart frame']}: {order}; Pac-Man order: {x['pac-man order']}")
    lines += ["", "## Markers", ""]
    for mk in r["markers"]:
        lines.append(f"### Marker {mk['marker']} — frame {mk['frame']}, {mk['time']} s, {mk['mode']} (phase {mk['phase']}, {mk['phase seconds']} s)")
        lines.append(f"Player tile {mk['player tile']}")
        for name, g in mk["ghosts"].items():
            lines.append(f"- {name}: tile {g['tile']}, {g['color']}{', in house' if g['in house'] else ''}")
        for d in mk["decisions in window"]:
            lines.append(f"  - {d['frame']} {d['ghost']} {d['mode']} target {d['target']} chose {d['chose']}" +
                         (f" (Sly d2 {d['sly d2']})" if d["sly d2"] is not None else ""))
        lines += [f"Verdict: {mk['verdict']}", ""]
    lines += ["## Implementation differences", "", f"{r['problem count']} found."]
    lines += [f"- {p}" for p in r["problems"][:60]]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("trace", type=Path)
    parser.add_argument("--window", type=float, default=8.0, help="seconds of decisions before each marker")
    args = parser.parse_args()
    report = analyse(args.trace, args.window)
    (args.trace / "analysis.json").write_text(json.dumps(report, indent=1) + "\n")
    text = markdown(report)
    (args.trace / "analysis.md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
