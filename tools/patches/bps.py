#!/usr/bin/env python3
"""Create BPS patches. Applying them is done by patches/apply_patch.py.

Unchanged bytes are read from the source, and moved bytes are copied from it, so a patch
carries only new bytes and never a copy of original code.
"""

from __future__ import annotations

from pathlib import Path
import sys
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "patches"))
from apply_patch import bps_apply  # noqa: E402,F401

MINIMUM_COPY = 6


def _number(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if not value:
            out.append(0x80 | byte)
            return bytes(out)
        out.append(byte)
        value -= 1


def create(source: bytes, target: bytes, metadata: bytes = b"") -> bytes:
    index: dict[bytes, list[int]] = {}
    for at in range(len(source) - 3):
        index.setdefault(source[at:at + 4], []).append(at)
    out = bytearray(b"BPS1" + _number(len(source)) + _number(len(target)) + _number(len(metadata)) + metadata)
    source_at, pending, at = 0, bytearray(), 0

    def flush() -> None:
        if pending:
            out.extend(_number((len(pending) - 1) << 2 | 1) + pending)
            pending.clear()

    def same(at: int) -> int:
        length = 0
        while at + length < min(len(source), len(target)) and source[at + length] == target[at + length]:
            length += 1
        return length

    while at < len(target):
        if same(at) >= 2 or (same(at) and at + 1 == len(target)):
            flush()
            length = same(at)
            out.extend(_number((length - 1) << 2))
            at += length
            continue
        best, where = 0, 0
        for start in index.get(target[at:at + 4], [])[:64]:
            length = 0
            while start + length < len(source) and at + length < len(target) and source[start + length] == target[at + length]:
                length += 1
            if length > best:
                best, where = length, start
        if best >= MINIMUM_COPY and best > same(at):
            flush()
            offset = where - source_at
            out.extend(_number((best - 1) << 2 | 2) + _number(abs(offset) << 1 | (offset < 0)))
            source_at = where + best
            at += best
            continue
        pending.append(target[at])
        at += 1
    flush()
    out += zlib.crc32(source).to_bytes(4, "little") + zlib.crc32(target).to_bytes(4, "little")
    out += zlib.crc32(out).to_bytes(4, "little")
    patch = bytes(out)
    if bps_apply(source, patch) != target:
        raise AssertionError("BPS round trip failed")
    return patch
