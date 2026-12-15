#!/usr/bin/env python3
"""Compare deterministic stock/0019 MAME traces and prove actor movement."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> tuple[list[dict[str, str]], dict[int, tuple[str, str, str, str]]]:
    normal = []
    ghost3 = {}
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        for row in reader:
            if row[0] == "G3":
                ghost3[int(row[1])] = tuple(row[2:6])
            else:
                normal.append(dict(zip(header, row, strict=True)))
    return normal, ghost3


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path)
    parser.add_argument("relocated", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    stock, stock_g3 = load(args.stock)
    relocated, relocated_g3 = load(args.relocated)
    if stock != relocated or stock_g3 != relocated_g3:
        raise SystemExit("stock and relocated MAME state traces differ")
    actor_positions = []
    for actor in range(3):
        actor_positions.append(sorted({
            (row[f"g{actor}_y"], row[f"g{actor}_x"])
            for row in stock if row[f"g{actor}_y"] != "00" or row[f"g{actor}_x"] != "00"
        }))
    actor_positions.append(sorted({
        (values[2], values[3]) for values in stock_g3.values()
        if values[2] != "00" or values[3] != "00"
    }))
    if any(len(positions) < 2 for positions in actor_positions):
        raise SystemExit("one or more ghost actors did not demonstrate position movement")
    first_active = next(
        int(row["frame"]) for row in stock
        if any(row[f"g{actor}_y"] != "00" or row[f"g{actor}_x"] != "00" for actor in range(3))
    )
    result = {
        "schema_version": "bpdx.0019-mame-comparison.v1",
        "behavior_identical": True,
        "trace_bytes_identical": args.stock.read_bytes() == args.relocated.read_bytes(),
        "stock_trace_sha256": sha256(args.stock),
        "relocated_trace_sha256": sha256(args.relocated),
        "normal_frame_records": len(stock),
        "ghost3_frame_records": len(stock_g3),
        "first_active_actor_frame": first_active,
        "unique_positions_per_ghost": [len(positions) for positions in actor_positions],
        "authentic_inputs": ["Coin 1", "1 Player Start", "P1 Right", "P1 Up", "P1 Left", "P1 Down"],
        "observed_ram": "0x6000-0x603B including live SAT-mirrored ghost Y/X fields",
    }
    data = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(data, encoding="utf-8")
    print(data, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
