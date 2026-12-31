#!/usr/bin/env python3
"""Move chosen maze color blocks to another color slot (Tighe, 2026-12-31).

    python3 tools/graphics/recolor_maze_blocks.py SPEC.json --base BUILD_DIR

Each maze's colors are 2-bit slot codes, one per block of 8 native pixels (a cell column) by
4 native scanlines, read by the maze drawer from the maze record's "colors" table
(tools/graphics/baby_maze.py decode: 12 rows of 14 bytes, two columns and two lines per byte,
mirrored about the middle). This tool rewrites only the listed codes, refusing any that do not
hold the spec's from_slot, then resets the chip's compensation byte at offset 0 so the 8 KiB
chip sums to $FF (as tools/graphics/apply_namco_font.py does).

The base is any build folder with mame-roms/babypac.zip and a manifest.json giving
mame_archive_sha256 (the archive must match it). The output is a new numbered folder,
dx-color-build-NN_<time>, with a manifest of hashes and a row in BUILD_HISTORY.md. No ROM
data is stored in the repository: the spec lists block positions only.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baby_maze  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
EXPERIMENTS = ROOT / "artifacts/semantic/experiments"
HISTORY = ROOT / "BUILD_HISTORY.md"
PREFIX = "dx-color-build-"
CHIPS = (("891-16-u09.764", 0x8000), ("891-11-u10.764", 0xA000),
         ("891-05-u11.764", 0xC000), ("891-06-u12.764", 0xE000))


class ColorError(Exception):
    pass


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def code_position(colors: int, column: int, line: int) -> tuple[int, int]:
    """(CPU address, bit shift) of a stored block code, as decode() reads it."""
    if not (baby_maze.FIRST_COLUMN <= column < 32 and 0 <= line < baby_maze.HALF_ROWS * 2):
        raise ColorError(f"block [{column}, {line}] is outside the stored half")
    offset = column - baby_maze.FIRST_COLUMN
    byte, part_high = offset // 2, offset % 2
    row, part_low = line // 2, line % 2
    part = part_high * 2 + part_low
    return colors + row * baby_maze.COLOR_ROWS + byte, 6 - 2 * part


def build(spec_path: Path, base: Path, parent: Path = EXPERIMENTS) -> dict:
    spec = json.loads(spec_path.read_text())
    base_manifest = json.loads((base / "manifest.json").read_text())
    archive_in = base / "mame-roms/babypac.zip"
    if sha256(archive_in.read_bytes()) != base_manifest["mame_archive_sha256"]:
        raise ColorError(f"{archive_in} does not match {base.name}'s manifest")
    with zipfile.ZipFile(archive_in) as z:
        members = {Path(n).name: z.read(n) for n in z.namelist()}
    cpu = bytearray(b"".join(members[name] for name, _ in CHIPS))   # $8000-$FFFF
    # Spec form 1: "maze" + "blocks" {from_slot, to_slot, list of [column, line]}.
    # Spec form 2: "mazes": [{"maze", "to_slot", "list" of [column, line, from_slot]}].
    groups = spec.get("mazes") or [{"maze": spec["maze"], "to_slot": spec["blocks"]["to_slot"],
                                     "list": [[c, l, spec["blocks"]["from_slot"]] for c, l in spec["blocks"]["list"]]}]
    summary = []
    for group in groups:
        maze = baby_maze.decode(bytes(cpu), group["maze"])
        colors = maze.addresses["colors"]
        moved = set()
        for column, line, from_slot in group["list"]:
            if maze.codes[line, column] != from_slot:
                raise ColorError(f"maze {group['maze']} block [{column}, {line}] has slot "
                                 f"{maze.codes[line, column]}, not {from_slot}")
            address, shift = code_position(colors, column, line)
            at = address - baby_maze.BASE
            cpu[at] = cpu[at] & ~(3 << shift) & 0xFF | group["to_slot"] << shift
            moved |= {(line, column), (47 - line, column)}
        check = baby_maze.decode(bytes(cpu), group["maze"])
        for key, code in maze.codes.items():
            want = group["to_slot"] if key in moved else code
            if check.codes[key] != want:
                raise ColorError(f"maze {group['maze']} block {key} decoded as {check.codes[key]}, expected {want}")
        summary.append({"maze": group["maze"], "colors_table": f"${colors:04X}", "blocks_moved": len(moved)})

    changed = {}
    for index, (name, start) in enumerate(CHIPS):
        rom = bytearray(cpu[index * 0x2000:(index + 1) * 0x2000])
        if rom != members[name]:
            rom[0] = (rom[0] + 0xFF - sum(rom)) & 0xFF   # compensation byte: the chip sums to $FF
            assert sum(rom) & 0xFF == 0xFF
            diff = [start + i for i in range(len(rom)) if rom[i] != members[name][i]]
            changed[name] = {"before_sha256": sha256(members[name]), "after_sha256": sha256(bytes(rom)),
                             "bytes_changed": len(diff), "addresses": [f"${a:04X}" for a in diff]}
            members[name] = bytes(rom)
    if not changed:
        raise ColorError("nothing changed")

    now = datetime.now().astimezone()
    numbers = [int(m[1]) for p in parent.glob(PREFIX + "*")
               if (m := re.fullmatch(re.escape(PREFIX) + r"(\d+)_\d{4}-\d{2}-\d{2}_\d{4}", p.name))]
    output = parent / f"{PREFIX}{max([0] + numbers) + 1:02d}_{now.strftime('%Y-%m-%d_%H%M')}"
    (output / "roms").mkdir(parents=True)
    (output / "mame-roms").mkdir()
    for name in changed:
        (output / "roms" / name).write_bytes(members[name])
    archive = output / "mame-roms/babypac.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(members):
            info = zipfile.ZipInfo(name, (1996, 12, 24, 23, 32, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, members[name])
    result = {
        "build": output.name,
        "built_at": now.isoformat(timespec="seconds"),
        "description": f"{base.name.split('_')[0]} with {spec['spec_id']}: {spec['description']}",
        "base_build": base.name,
        "spec": str(spec_path.resolve().relative_to(ROOT)),
        "spec_sha256": sha256(spec_path.read_bytes()),
        "mazes": summary,
        "changed": changed,
        "mame_archive_sha256": sha256(archive.read_bytes()),
        "other_files": "unchanged from the base build",
        "status": "created",
    }
    (output / "manifest.json").write_text(json.dumps(result, indent=2) + "\n")
    if parent == EXPERIMENTS:
        chips = ", ".join(f"{name.split('-')[-1].split('.')[0].upper()} `{info['after_sha256']}`"
                          for name, info in changed.items())
        with HISTORY.open("a") as stream:
            stream.write(f"| {now.strftime('%Y-%m-%d %H:%M')} | `{output.name}` | {result['description']} | "
                         f"{chips} | `{result['mame_archive_sha256']}` | none yet |\n")
    return {"output_directory": str(output), **result}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("spec", type=Path)
    parser.add_argument("--base", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = build(args.spec, args.base.resolve())
    except (ColorError, OSError, KeyError, zipfile.BadZipFile) as error:
        parser.exit(2, f"color error: {error}\n")
    print(json.dumps(result, indent=2))
    print(f'\nPlay:\nmame babypac -rompath "{result["output_directory"]}/mame-roms" -window -skip_gameinfo')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
