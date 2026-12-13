#!/usr/bin/env python3
"""Extract a frame-bounded, valid CSV evidence slice from a MAME trace."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--first-frame", type=int, required=True)
    parser.add_argument("--last-frame", type=int, required=True)
    args = parser.parse_args()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.input.open(newline="") as source, args.output.open("w", newline="") as destination:
        reader = csv.DictReader(source)
        if reader.fieldnames is None:
            raise SystemExit(f"missing CSV header: {args.input}")
        writer = csv.DictWriter(destination, fieldnames=reader.fieldnames)
        writer.writeheader()
        for row in reader:
            if row["kind"] == "metadata":
                writer.writerow(row)
                continue
            frame = int(row["frame"])
            if args.first_frame <= frame <= args.last_frame:
                writer.writerow(row)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
