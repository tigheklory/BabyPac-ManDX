#!/usr/bin/env python3
"""Create/apply simple IPS patches; never modifies the source file in place."""
from __future__ import annotations

import argparse
import pathlib
import sys

MAGIC = b"PATCH"
EOF = b"EOF"


def create(old: bytes, new: bytes) -> bytes:
    if len(old) != len(new):
        raise ValueError("foundation tool requires equal-size ROM images")
    out = bytearray(MAGIC)
    pos = 0
    while pos < len(old):
        if old[pos] == new[pos]:
            pos += 1
            continue
        start = pos
        while pos < len(old) and old[pos] != new[pos] and pos - start < 65535:
            pos += 1
        out += start.to_bytes(3, "big")
        out += (pos - start).to_bytes(2, "big")
        out += new[start:pos]
    return bytes(out + EOF)


def apply(old: bytes, patch: bytes) -> bytes:
    if not patch.startswith(MAGIC):
        raise ValueError("not an IPS patch")
    out = bytearray(old)
    pos = len(MAGIC)
    while patch[pos:pos + 3] != EOF:
        offset = int.from_bytes(patch[pos:pos + 3], "big")
        size = int.from_bytes(patch[pos + 3:pos + 5], "big")
        pos += 5
        if size == 0:
            run_size = int.from_bytes(patch[pos:pos + 2], "big")
            value = patch[pos + 2]
            pos += 3
            out[offset:offset + run_size] = bytes([value]) * run_size
        else:
            out[offset:offset + size] = patch[pos:pos + size]
            pos += size
    return bytes(out)


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    make = sub.add_parser("create")
    make.add_argument("original", type=pathlib.Path)
    make.add_argument("modified", type=pathlib.Path)
    make.add_argument("patch", type=pathlib.Path)
    use = sub.add_parser("apply")
    use.add_argument("original", type=pathlib.Path)
    use.add_argument("patch", type=pathlib.Path)
    use.add_argument("output", type=pathlib.Path)
    args = parser.parse_args()

    if args.action == "create":
        data = create(args.original.read_bytes(), args.modified.read_bytes())
        args.patch.parent.mkdir(parents=True, exist_ok=True)
        args.patch.write_bytes(data)
    else:
        data = apply(args.original.read_bytes(), args.patch.read_bytes())
        if args.output.resolve() == args.original.resolve():
            raise ValueError("refusing to overwrite original")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
