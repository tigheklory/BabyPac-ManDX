#!/usr/bin/env python3
"""Compare captured Baby Pac-Man ghost decisions with the reference (Prompt 0032).

Reads decisions.bin and frames.bin written by tools/mame/bpdx0032_ai_capture.lua."""

from __future__ import annotations

import collections
import json
from pathlib import Path
import struct
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/ai"), str(ROOT / "tools/graphics")]
import baby_maze  # noqa: E402
import baby_namco as ref  # noqa: E402
import namco_reference as namco  # noqa: E402

SNAP = 0x50
RECORD = struct.calcsize("<IBBBH") + SNAP
FRIGHT, EYES = (0x08, 0x04, 0x02, 0x01), (0x10, 0x20, 0x40, 0x80)
MAZES = {0x8028: 1, 0x802A: 2, 0x802C: 3}
COMMIT = {0: 0xABE0, 1: 0xAFD6, 2: 0xB3DE, 3: 0xB7BE}  # STA node in each ghost's commit code


def rom() -> bytes:
    spec = json.loads((ROOT / "specs/graphics/0031_mazes.json").read_text())
    with zipfile.ZipFile(ROOT / "roms/babypac.zip") as package:
        return b"".join(package.read(name) for name in spec["baby_pac_man"]["members"])


PLAN = struct.calcsize("<IIBBBB") + SNAP


def plans(folder: Path) -> list[tuple]:
    """Look-ahead plan-key writes (directional-eyes step 3): (frame, decisions written before,
    ghost, key, planned node, planned direction, RAM). Empty for other builds."""
    path = folder / "plans.bin"
    data = path.read_bytes() if path.exists() else b""
    return [struct.unpack_from("<IIBBBB", data, at) + (data[at + 12:at + PLAN],)
            for at in range(0, len(data) - PLAN + 1, PLAN)]


def plan_reference(image: bytes, navigation: dict, ram: bytes, g: int, key: int, slots: dict) -> tuple | None:
    """The reference decision for a plan: Namco's choice at the corridor end the key names, from
    the RAM when the plan was made, with the ghost placed at that end."""
    maze = MAZES.get(ram[0x3C] << 8 | ram[0x3D])
    if maze is None:
        return None
    node, high = key & 0x7F, bool(key & 0x80)
    start = navigation[maze] - 0x8000 + node * 10
    record = image[start:start + 10]
    y, x = ram[0x17 + 4 * g], ram[0x18 + 4 * g]
    end = record[1] if high else record[0]
    if node <= 0x2A:
        x = end
    else:
        y = end
    target = ref.targets(ram, bool(ram[0x27] & 1), slots)[g]
    return ref.decide(record, 4 if high else 0, y, x, ram[0x15 + 4 * g], target)


def decisions(folder: Path, image: bytes, slots: dict[int, str] | None = None) -> dict:
    slots = slots or ref.PERSONALITY
    data = (folder / "decisions.bin").read_bytes()
    navigation = {m: baby_maze.decode(image, m).addresses["navigation"] for m in (1, 2, 3)}
    counts, problems, notes = collections.Counter(), [], collections.Counter()
    # Plans: every plan made is checked against the reference; a commit made while its ghost held
    # a plan for that corridor end must be the plan.
    planned = plans(folder)
    for frame, _, g, key, pnode, pdir, ram in planned:
        if key == 0:
            continue
        want = plan_reference(image, navigation, ram, g, key, slots)
        if want is None:
            counts["plan without a maze pointer"] += 1
            continue
        got = (pnode, pdir)
        counts[f"plan ghost {g}" + (" match" if got == want else " MISMATCH")] += 1
        if got != want and len(problems) < 20:
            problems.append({"plan_frame": frame, "ghost": g, "key": f"{key:02X}", "got": got, "want": want})
    holding = {g: None for g in range(4)}  # the ghost's latest plan key write, in capture order
    order = sorted(range(len(planned)), key=lambda i: planned[i][1])
    next_plan = 0
    for index, at in enumerate(range(0, len(data) - RECORD + 1, RECORD)):
        while next_plan < len(order) and planned[order[next_plan]][1] <= index:
            item = planned[order[next_plan]]
            holding[item[2]] = item
            next_plan += 1
        frame, g, node, previous, pc = struct.unpack_from("<IBBBH", data, at)
        ram = data[at + 9:at + RECORD]
        old = ram[0x16 + 4 * g]
        plan = holding[g]
        if plan and plan[3] and pc == COMMIT[g] and plan[3] == (old | (0x80 if ram[0x0F] == 4 else 0)) \
                and not (ram[0x08] & FRIGHT[g] or ram[0x12] & EYES[g]):
            got = (node, ram[0x15 + 4 * g])
            same = got == (plan[4], plan[5])
            counts[f"commit from plan ghost {g}" + (" match" if same else " MISMATCH")] += 1
            if not same and len(problems) < 20:
                problems.append({"frame": frame, "ghost": g, "old_node": old, "got": got,
                                 "plan": (plan[4], plan[5]), "plan_frame": plan[0]})
            continue
        if pc != COMMIT[g] or node == 0:
            counts["writes outside the commit code (setup, house, tunnels)"] += 1
            continue
        if ram[0x08] & FRIGHT[g] or ram[0x12] & EYES[g] or old in (0, 0x2B, 0x2C):
            counts["other paths (frightened, eyes, house, tunnels)"] += 1
            continue
        maze = MAZES.get(ram[0x3C] << 8 | ram[0x3D])
        if maze is None:
            counts["no maze pointer"] += 1
            continue
        start = navigation[maze] - 0x8000 + old * 10
        record = image[start:start + 10]
        chase = bool(ram[0x27] & 1)
        target = ref.targets(ram, chase, slots)[g]
        want = ref.decide(record, ram[0x0F], ram[0x17 + 4 * g], ram[0x18 + 4 * g], previous, target)
        got = (node, ram[0x15 + 4 * g])
        key = f"maze {maze} ghost {g} {'chase' if chase else 'scatter'}"
        counts[key + (" match" if got == want else " MISMATCH")] += 1
        if got != want and len(problems) < 20:
            problems.append({"frame": frame, "ghost": g, "maze": maze, "old_node": old, "previous": previous,
                             "pc": f"{pc:04X}", "got": got, "want": want, "target": target, "group": ram[0x0F],
                             "phase": ram[0x27], "player": [ram[4], ram[6], ram[7]]})
        # coverage notes
        here = ref.tile(ram[0x17 + 4 * g], ram[0x18 + 4 * g])
        if not (0 <= target[0] <= 23 and 0 <= target[1] <= 27):
            notes["target off the maze"] += 1
        if ram[4] == 0x80 and slots[g] in ("pinky", "inky") and chase:
            notes["player facing up, Pippy or Dinky chasing (up error)"] += 1
        if slots[g] == "clyde" and chase:
            near = namco.distance(ref.encode(*ref.tile(ram[6], ram[7])), ref.encode(*here)) < 64
            notes["Sly near the player (retreats)" if near else "Sly far from the player (chases)"] += 1
        ways = [b for b, o in ref.ROUTE_OFFSET.items() if record[o + ram[0x0F]] and b != {0x10: 0x20, 0x20: 0x10, 0x40: 0x80, 0x80: 0x40}.get(previous)]
        dist = []
        for b in ways:
            d = namco.VECTORS[ref.NATIVE[b]]
            cand = ref.encode(*here)
            cand = ((cand[0] + d[0]) & 0xFF, (cand[1] + d[1]) & 0xFF)
            dist.append(namco.distance(ref.encode(*target), cand))
        if len(ways) >= 2:
            notes["decisions with two or more ways"] += 1
            if dist.count(min(dist)) > 1:
                notes["equal-distance ties"] += 1
    return {"decisions": dict(sorted(counts.items())), "coverage": dict(sorted(notes.items())), "mismatches": problems}


def schedule(folder: Path) -> dict:
    """Replay the scheduler from the per-frame RAM and compare counter, phase and flags."""
    data = (folder / "frames.bin").read_bytes()
    frames = [data[i:i + SNAP] for i in range(0, len(data), SNAP)]
    mismatch, phases, resets, reversals = [], collections.Counter(), 0, 0
    frames = frames[600:]  # after the power-on RAM test
    for before, after in zip(frames, frames[1:]):
        if before[0x02] == after[0x02]:
            continue  # no video IRQ between samples
        ran = after[0x0D:0x0F] != before[0x0D:0x0F] or after[0x27:0x2A] != before[0x27:0x2A]
        if not ran:
            continue
        phases[after[0x27]] += 1
        if after[0x0D] << 8 | after[0x0E] == 0 and (before[0x0D] << 8 | before[0x0E]) > 1:
            resets += 1
        if after[0x27] == before[0x27] + 1:
            level = after[0x39]
            limits = ref.limit_frames(level)
            count = after[0x0D] << 8 | after[0x0E]
            if before[0x27] >= len(limits) or count != limits[before[0x27]] or after[0x28] != 0x0F and after[0x28] == 0:
                mismatch.append((before[0x27], count, level))
        for g in range(4):
            if before[0x28] & (1 << g) and not after[0x28] & (1 << g):
                reversals += 1
    # The counter never moves while a ghost is frightened, and restarts after a life or level start.
    advanced_while_frightened = sum(1 for b, a in zip(frames, frames[1:]) if b[0x08] & 0x0F and a[0x08] & 0x0F
                                    and (a[0x0D] << 8 | a[0x0E]) > (b[0x0D] << 8 | b[0x0E]))
    restarts, missed = 0, 0
    for i in range(1, len(frames)):
        if frames[i - 1][0x16] != 0 and frames[i][0x16] == 0 and not frames[i][0x12] & 0x10:  # Binky put back
            later = next((f for f in frames[i:i + 2000] if f[0x2A] & 0x40 and f[0x16] != 0), None)
            if later is None:
                continue
            count = later[0x0D] << 8 | later[0x0E]
            restarts += count < 300 and later[0x27] == 0
            missed += not (count < 300 and later[0x27] == 0)
    return {"phase_frames": dict(sorted(phases.items())), "schedule_resets": resets,
            "counter_advanced_while_frightened": advanced_while_frightened,
            "restarts_after_start_positions": restarts, "start_positions_without_restart": missed,
            "phase_changes_off_their_limit": mismatch[:10], "ghost_reversals_done": reversals}


def main() -> None:
    image = rom()
    report = {}
    for folder in sys.argv[1:]:
        path = Path(folder)
        report[path.name] = {**decisions(path, image), "schedule": schedule(path)}
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
