#!/usr/bin/env python3
"""Pack the maze wall bitmaps into per-maze cell dictionaries (docs/design/MAZE_PACKING.md).

The base build (namco-ai-build-04 by default) is recomputed from tracked sources and checked
by hash. Its three 2,688-byte wall bitmaps become a map of 336 two-byte cell addresses plus
a dictionary of unique 8-byte cells each. A new draw routine (specs/graphics/maze_pack.asm)
replaces the two original draw passes, cycle for cycle. Before building, the new routine's
VRAM writes, read through the final ROM bytes, must equal the original's for every maze.
The rest of the old bitmap area becomes $FF: free space for later features.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/ai"))
sys.path.insert(0, str(ROOT / "tools/graphics"))
import build_ghost_artwork as artwork  # noqa: E402
import build_namco_ai as ai  # noqa: E402
from build_ghost_artwork import BASE, ArtworkError, colors, number, rom_remapper  # noqa: E402

SPEC = ROOT / "specs/graphics/maze_pack_01.json"
BANDS, CELLS = 12, 28  # one band = one 8-pixel native row of 28 cells


def pack(bitmap: bytes, at: int, width: int = 2) -> bytes:
    """The packed maze placed at address at: 336 cell references, then the dictionary of
    unique cells in first-seen order. width 2 (maze_pack.asm): big-endian cell addresses;
    width 1 (maze_pack2.asm): cell numbers, cell n at at + 336 + 8n."""
    cells = [bitmap[i:i + 8] for i in range(0, len(bitmap), 8)]
    order: dict[bytes, int] = {}
    for cell in cells:
        order.setdefault(cell, len(order))
    if width == 1:
        if len(order) > 256:
            raise ArtworkError(f"{len(order)} unique cells do not fit one-byte cell numbers")
        return bytes(order[cell] for cell in cells) + b"".join(order)
    dictionary = at + 2 * len(cells)
    return b"".join((dictionary + 8 * order[cell]).to_bytes(2, "big") for cell in cells) + b"".join(order)


def original_writes(bitmap: bytes) -> list[tuple[int, int]]:
    """VRAM (address, byte) writes of the original $9368-$93C4, in order."""
    writes = []
    for band in range(BANDS):  # pass 1
        for i in range(CELLS * 8):
            writes.append((0x2020 + band * 0x100 + i, bitmap[band * CELLS * 8 + i]))
    for band in range(BANDS):  # pass 2, the mirror
        source = (BANDS - 1 - band) * CELLS * 8
        for cell in range(CELLS):
            for k in range(8):
                writes.append((0x2C20 + band * 0x100 + cell * 8 + k, bitmap[source + cell * 8 + 7 - k]))
    return writes


def packed_writes(rom: bytes, at: int, width: int = 2) -> list[tuple[int, int]]:
    """The same for the new routine, following specs/graphics/maze_pack.asm (width 2) or
    maze_pack2.asm (width 1) step by step and reading every cell reference and cell byte from
    the final ROM image (rom starts at $8000)."""
    def word(address: int) -> int:
        if width == 1:
            index = address - at  # 2 * cell position, as for width 2
            return at + BANDS * CELLS + 8 * rom[at + index // 2 - BASE]
        return rom[address - BASE] << 8 | rom[address - BASE + 1]
    writes = []
    for band in range(BANDS):
        for cell in range(CELLS):
            source = word(at + 2 * (band * CELLS + cell))
            for k in range(8):
                writes.append((0x2020 + band * 0x100 + cell * 8 + k, rom[source - BASE + k]))
    for band in range(BANDS):
        for cell in range(CELLS):
            source = word(at + 2 * ((BANDS - 1 - band) * CELLS + cell))
            for k in range(8):
                writes.append((0x2C20 + band * 0x100 + cell * 8 + k, rom[source - BASE + 7 - k]))
    return writes


def replacement(spec: dict, original: bytes, start: int, value: bytes, symbol: str, why: str) -> dict:
    place = {"cpu": "vidiot_mc6809", "address_space": "program",
             "start": f"0x{start:04X}", "end_exclusive": f"0x{start + len(value):04X}"}
    return {"id": f"maze_pack_{start:04x}", "semantic_symbol": symbol, "classification": "modified",
            "feature_id": spec["feature_id"], "rationale": why, "original": place, "destination": place,
            "expected_hex": original[start - BASE:start - BASE + len(value)].hex(),
            "source": {"kind": "inline_hex", "hex": value.hex()}}


def declared(spec: dict) -> tuple[bytes, list[dict], dict, str]:
    """Original image, the full change list of this build, a report and the listing."""
    ai_spec = json.loads((ROOT / spec["base_ai_spec"]).read_text())
    original, changes, _, _ = ai.declared_changes(ai_spec)
    base = artwork.declared_image(ai_spec, original, changes)
    if rom_remapper.sha256_bytes(base) != spec["base_output_sha256"]:
        raise ArtworkError(f"the recomputed base is not {spec['base_build']}")
    start, end = number(spec["region"]["start"]), number(spec["region"]["end"]) + 1
    stub, stub_end = number(spec["stub"]["start"]), number(spec["stub"]["end"]) + 1
    if base[stub - BASE:stub_end - BASE].hex() != spec["stub"]["original_hex"]:
        raise ArtworkError("the base build's maze draw code is not the expected original")
    size = spec["bitmap_size"]
    width = spec.get("index_bytes", 2)
    pointers = [number(p) for p in spec["bitmap_pointers"]]
    bitmaps = []
    for pointer in pointers:
        at = base[pointer - BASE] << 8 | base[pointer - BASE + 1]
        if not start <= at <= end - size:
            raise ArtworkError(f"the bitmap at ${at:04X} is outside the packed region")
        bitmaps.append((at, base[at - BASE:at - BASE + size]))
    if sorted(at for at, _ in bitmaps) != list(range(start, end, size)):
        raise ArtworkError("the three bitmaps do not fill the region exactly")

    # Code first, then the packed mazes, then $FF.
    source = (ROOT / spec["source"]).read_text()
    head, rest = source.split(";; stub\n")
    stub_text, code_text = rest.split(";; code\n")
    text = (f"AFTER   equ   ${number(spec['stub']['after']):04X}\n" + head +
            f"        org   ${stub:04X}\n" + stub_text + f"        org   ${start:04X}\n" + code_text)
    data, listing = ai.assemble("        opt   c\n" + text)
    code_end = max(a for a in data if start <= a < end) + 1
    if any(not (start <= a < end or stub <= a < stub_end) for a in data):
        raise ArtworkError("assembled bytes outside the stub and the region")
    region = bytearray(number(spec["fill"]) for _ in range(end - start))
    for address, value in data.items():
        if start <= address < end:
            region[address - start] = value
    at, report = code_end, {"code_bytes": code_end - start, "mazes": {}}
    table = bytearray()
    placed = []
    for number_, (pointer, (old_at, bitmap)) in enumerate(zip(pointers, bitmaps), start=1):
        blob = pack(bitmap, at, width)
        region[at - start:at - start + len(blob)] = blob
        table += at.to_bytes(2, "big")
        placed.append((number_, at, bitmap))
        report["mazes"][str(number_)] = {"bitmap_was": f"${old_at:04X}", "packed_at": f"${at:04X}",
                                         "unique_cells": (len(blob) - width * BANDS * CELLS) // 8, "bytes": len(blob)}
        at += len(blob)
    image = bytearray(base)
    image[start - BASE:end - BASE] = region
    for number_, packed_at, bitmap in placed:
        if packed_writes(bytes(image), packed_at, width) != original_writes(bitmap):
            raise ArtworkError(f"maze {number_}: the packed routine would not write the same VRAM")
    report["free"] = {"start": f"${at:04X}", "end": f"${end - 1:04X}", "bytes": end - at}
    stub_bytes = bytes(data.get(a, number(spec["fill"])) for a in range(stub, stub_end))

    kept = [c for c in changes if not (start <= number(c["original"]["start"]) < end)]
    if len(changes) - len(kept) != 3 or any(
            number(c["original"]["start"]) < end and number(c["original"]["end_exclusive"]) > start for c in kept):
        raise ArtworkError("the base build's bitmap changes are not exactly the three whole bitmaps")
    for c in kept:
        s, e = number(c["original"]["start"]), number(c["original"]["end_exclusive"])
        if (s < stub_end and e > stub) or (s < pointers[-1] + 2 and e > pointers[0]):
            raise ArtworkError(f"the base build already changes ${s:04X}, which this build replaces")
    kept += [
        replacement(spec, original, start, bytes(region), "MAZE_PACK_REGION",
                    "Packed maze walls and their draw routine, in the old bitmap area; the rest is free ($FF)."),
        replacement(spec, original, stub, stub_bytes, "MAZE_PACK_STUB",
                    "The two original draw passes now call the packed-maze routine."),
        replacement(spec, original, pointers[0], bytes(table), "MAZE_PACK_POINTERS",
                    "Maze table offset 6 points to the packed mazes instead of the bitmaps."),
    ]
    return original, kept, report, listing


def build(parent: Path, spec_path: Path = SPEC) -> dict:
    spec = json.loads(spec_path.read_text())
    original, changes, report, listing = declared(spec)
    identity = rom_remapper.sha256_bytes(artwork.declared_image(spec, original, changes))
    for _, path in artwork.numbered_builds(parent, spec["build_prefix"]):
        audit = path / "build_audit.json"
        if audit.exists() and json.loads(audit.read_text()).get("output_sha256") == identity:
            return {"output_directory": str(path), "status": "unchanged", **json.loads(audit.read_text())}
    now = datetime.now().astimezone()
    output = artwork.next_build(parent, spec["build_prefix"], now)
    extra = {"built_at": now.isoformat(timespec="seconds"), "base_build": spec["base_build"], "packing": report}
    result = artwork.assemble({**spec, "spec_id": output.name}, changes, {}, extra, output, colors.ARCHIVE)
    (output / "maze_pack.lst").write_text(listing)
    artwork.record_history(result, extra["built_at"], spec["history_note"])
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output-parent", type=Path, default=artwork.EXPERIMENTS)
    parser.add_argument("--spec", type=Path, default=SPEC)
    parser.add_argument("--check-only", action="store_true", help="pack and check, report, do not build")
    args = parser.parse_args()
    try:
        if args.check_only:
            print(json.dumps(declared(json.loads(args.spec.read_text()))[2], indent=2))
            return 0
        result = build(args.output_parent.resolve(), args.spec.resolve())
    except (ArtworkError, OSError, colors.VariableRelocationError, artwork.shared.ExperimentError,
            rom_remapper.SemanticBuildError) as error:
        parser.exit(2, f"maze pack error: {error}\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("members", "changed_bytes")}, indent=2))
    print(f'\nPlay:\ncd {ROOT} && mame babypac -rompath "{result["output_directory"]}/mame-roms" -window -skip_gameinfo')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
