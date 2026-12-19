#!/usr/bin/env python3
"""Directional ghost eyes (docs/design/DIRECTIONAL_GHOST_EYES.md).

import  copies Tighe's edited frames from the local working folder into tracked artwork:
        the eight body frames whole (they are his own body art with moved eyes) and, for
        the returning eyes, only the pixels he changed from the original $5C pattern, as
        with his mazes. His working files are never changed.
build   step 1: a build on maze-pack-build-03 that loads the eye patterns into borrowed
        sprite slots while a game is in progress, without displaying them.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/ai"))
sys.path.insert(0, str(ROOT / "tools/graphics"))
import build_ghost_artwork as artwork  # noqa: E402
import build_namco_ai as ai  # noqa: E402
import pack_mazes  # noqa: E402
from build_ghost_artwork import BASE, ArtworkError, colors, number, rom_remapper  # noqa: E402

SPEC = ROOT / "specs/graphics/eyes_01.json"
TABLE = 0xF4C2
DIRECTIONS = ("right", "down", "left", "up")


def mask(path: Path) -> list[list[int]]:
    """16x16 portrait frame -> rows of 0/1 (opaque = 1). Refuses anything but 16x16."""
    image = Image.open(path).convert("RGBA")
    if image.size != (16, 16):
        raise ArtworkError(f"{path.name} is {image.size[0]}x{image.size[1]}, not 16x16")
    alpha = image.getchannel("A")
    return [[1 if alpha.getpixel((x, y)) >= 128 else 0 for x in range(16)] for y in range(16)]


def native_bytes(rows: list[list[int]]) -> bytes:
    """Portrait (as on the installed monitor) -> the TMS9928A pattern's 32 bytes."""
    native = [[rows[x][15 - y] for x in range(16)] for y in range(16)]  # 90 degrees back
    words = [sum(bit << (15 - x) for x, bit in enumerate(row)) for row in native]
    return bytes(w >> 8 for w in words) + bytes(w & 0xFF for w in words)


def portrait_rows(pattern: bytes) -> list[list[int]]:
    """Inverse of native_bytes."""
    native = [[((pattern[y] << 8 | pattern[y + 16]) >> (15 - x)) & 1 for x in range(16)] for y in range(16)]
    return [[native[15 - x][y] for x in range(16)] for y in range(16)]


def rom_pattern(rom: bytes, name: int) -> bytes:
    at = TABLE - BASE + name * 8
    return rom[at:at + 32]


def base_image(spec: dict) -> tuple[bytes, list[dict], dict, bytes]:
    """(original, base changes, base spec, base image), checked against the recorded hash."""
    pack_spec = json.loads((ROOT / spec["base_pack_spec"]).read_text())
    original, changes, _, _ = pack_mazes.declared(pack_spec)
    base = artwork.declared_image(pack_spec, original, changes)
    if rom_remapper.sha256_bytes(base) != spec["base_output_sha256"]:
        raise ArtworkError(f"the recomputed base is not {spec['base_build']}")
    return original, changes, pack_spec, base


def import_art(spec: dict) -> dict:
    """Copy the working frames into tracked artwork. Returns what was written."""
    work, out = ROOT / spec["working_directory"], ROOT / spec["artwork_directory"]
    original = base_image(spec)[3]
    out.mkdir(parents=True, exist_ok=True)
    record = {"imported": datetime.now().astimezone().isoformat(timespec="seconds"), "files": {}}
    for direction in DIRECTIONS:
        for frame in (1, 2):
            name = f"body_{direction}_frame-{frame}.png"
            mask(work / name)  # refuse a wrong size before copying
            shutil.copyfile(work / name, out / name)
            record["files"][name] = hashlib.sha256((work / name).read_bytes()).hexdigest()
    for name in spec.get("extra_art", []):  # step 5: the bodies without eyes
        mask(work / name)
        shutil.copyfile(work / name, out / name)
        record["files"][name] = hashlib.sha256((work / name).read_bytes()).hexdigest()
    eyes = portrait_rows(rom_pattern(original, 0x5C))
    changes = {}
    for direction in DIRECTIONS:
        path = work / "returning-eyes" / f"eyes_{direction}.png"
        rows = mask(path)
        changes[direction] = {
            "set": [[x, y] for y in range(16) for x in range(16) if rows[y][x] and not eyes[y][x]],
            "clear": [[x, y] for y in range(16) for x in range(16) if eyes[y][x] and not rows[y][x]]}
        record["files"][f"returning-eyes/eyes_{direction}.png"] = hashlib.sha256(path.read_bytes()).hexdigest()
    (out / "returning-eyes_changes.json").write_text(json.dumps(
        {"note": "Tighe's returning eyes: pixels set or cleared from the original $5C pattern, portrait x,y.",
         **changes}, indent=1) + "\n")
    (out / "provenance.json").write_text(json.dumps(record, indent=2) + "\n")
    return record


def patterns(spec: dict, rom: bytes) -> dict[int, bytes]:
    """Slot pattern name -> the 32 bytes to load, from tracked artwork. rom is the base
    build's image: $54/$58 hold Tighe's body frames there."""
    folder = ROOT / spec["artwork_directory"]
    for name, slot in spec["unchanged"].items():
        if name.endswith(".png") and native_bytes(mask(folder / name)) != rom_pattern(rom, number(slot)):
            raise ArtworkError(f"{name} was expected to equal pattern {slot}")
    eyes_changes = json.loads((folder / "returning-eyes_changes.json").read_text())
    result = {}
    for slot in spec["slots"] + spec.get("labeled", []):
        if "art" in slot:
            data = native_bytes(mask(folder / slot["art"]))
        else:
            rows = portrait_rows(rom_pattern(rom, 0x5C))
            for x, y in eyes_changes[slot["eyes"]]["set"]:
                rows[y][x] = 1
            for x, y in eyes_changes[slot["eyes"]]["clear"]:
                rows[y][x] = 0
            move = slot.get("move_right_eye")  # step 5: portrait columns 9-15 move by this many
            if move:
                right = [[rows[y][x] if x >= 9 else 0 for x in range(16)] for y in range(16)]
                rows = [[rows[y][x] if x < 9 else 0 for x in range(16)] for y in range(16)]
                for y in range(16):
                    for x in range(9, 16):
                        if right[y][x]:
                            if not 0 <= x + move < 16 or (x + move < 9 and rows[y][x + move]):
                                raise ArtworkError(f"moving the right eye of {slot['eyes']} runs into the left eye or the edge")
                            rows[y][x + move] = 1
            data = native_bytes(rows)
        result[number(slot["pattern"])] = data
    return result


def hooks(spec: dict) -> list[dict]:
    """Fixed-address patches: step 1 names one "hook", later steps a list of "hooks"."""
    return spec.get("hooks") or [spec["hook"]]


def source_text(spec: dict, start: int) -> str:
    """Assembler text from the spec's sources. A ";; hook" section goes at the first hook,
    ";; hook $XXXX" at that address, and every ";; code" section in the free area."""
    fixed, code = [], []
    for name in spec.get("sources") or [spec["source"]]:
        section = None
        for line in (ROOT / name).read_text().splitlines(keepends=True):
            if line.startswith(";; hook"):
                address = line[len(";; hook"):].strip().lstrip("$")
                at = int(address, 16) if address else number(hooks(spec)[0]["address"])
                section = [f"        org   ${at:04X}\n"]
                fixed.append(section)
            elif line.startswith(";; code"):
                section = code
            elif section is None:
                fixed.append([line])
            else:
                section.append(line)
    return "".join("".join(part) for part in fixed) + f"        org   ${start:04X}\n" + "".join(code)


def declared(spec: dict) -> tuple[bytes, list[dict], dict, str]:
    original, changes, _, base = base_image(spec)
    fixed = []
    for hook in hooks(spec):
        at, size = number(hook["address"]), len(hook["original_hex"]) // 2
        if base[at - BASE:at - BASE + size].hex() != hook["original_hex"]:
            raise ArtworkError(f"${at:04X}: the hook bytes are not the expected {hook['original_hex']}")
        fixed.append((at, size, hook))
    for item in spec.get("expect", []):  # base-build code the new code calls or jumps into
        at, want = number(item["address"]), item["hex"]
        if base[at - BASE:at - BASE + len(want) // 2].hex() != want:
            raise ArtworkError(f"${at:04X} ({item['name']}): the base build does not have {want} there")
    start, end = number(spec["free"]["start"]), number(spec["free"]["end"]) + 1
    if any(value != number(spec["fill"]) for value in base[start - BASE:end - BASE]):
        raise ArtworkError("the free area is not free in the base build")
    slots = patterns(spec, base)
    labeled = {number(item["pattern"]): item["label"] for item in spec.get("labeled", [])}
    table_slots = {name: data for name, data in slots.items() if name not in labeled}
    if spec.get("contiguous_slots") and list(table_slots) != list(range(0xD0, 0xD0 + 4 * len(table_slots), 4)):
        raise ArtworkError("the copy writes the slots as one run from $D0: they must be $D0, $D4, ... in order")
    table = b"".join(bytes([name]) + data for name, data in table_slots.items()) + b"\0"
    def fcb(data: bytes) -> str:
        return "".join(f"        fcb   {','.join(f'${b:02X}' for b in data[i:i + 16])}\n" for i in range(0, len(data), 16))
    text = (source_text(spec, start) + "ETAB\n" + fcb(table) +
            "".join(f"{label}\n" + fcb(slots[name]) for name, label in labeled.items()))
    data, listing = ai.assemble("        opt   c\n" + text)
    if any(not (start <= a < end or any(at <= a < at + size for at, size, _ in fixed)) for a in data):
        raise ArtworkError("assembled bytes outside the hooks and the free area")
    used_end = max(a for a in data if start <= a < end) + 1
    block = bytes(data[a] for a in range(start, used_end))

    def change(at: int, value: bytes, symbol: str, why: str) -> dict:
        return pack_mazes.replacement(spec, original, at, value, symbol, why) | {"id": f"eyes_{at:04x}"}

    def carve(items: list[dict], lo: int, hi: int, free: bool, suffix: str) -> list[dict]:
        """Take [lo, hi) out of the base changes, keeping their bytes on both sides. The
        packing declared the whole old bitmap area, free part included, as one change, and
        the hooks land inside earlier changes (the 0030 selector and color routine)."""
        result = []
        for item in items:
            s, e = number(item["original"]["start"]), number(item["original"]["end_exclusive"])
            if s < hi and e > lo:
                value = bytes.fromhex(item["source"]["hex"])
                if free and any(value[a - s] != number(spec["fill"]) for a in range(max(s, lo), min(e, hi))):
                    raise ArtworkError(f"${s:04X}: the area used here is not free in the base change")
                if s < lo:
                    result.append(change(s, value[:lo - s], item["semantic_symbol"], item["rationale"]) | {"id": item["id"]})
                if e > hi:
                    result.append(change(hi, value[hi - s:], item["semantic_symbol"] + suffix, item["rationale"]))
            else:
                result.append(item)
        return result

    split = carve(changes, start, used_end, True, "_FREE")
    for at, size, _ in fixed:
        split = carve(split, at, at + size, False, "_REST")
    changes = split + [
        change(at, bytes(data.get(a, number(spec["fill"])) for a in range(at, at + size)),
               hook.get("symbol", "EYES_HOOK"),
               hook.get("why", "The end of the sprite-table copy jumps to the eye loader."))
        for at, size, hook in fixed] + [
        change(start, block, "EYES_LOADER", spec.get("loader_why", "Eye loader and Tighe's eye patterns, in space freed by the maze packing.")),
    ]
    entries = {}
    for label in spec.get("decision_entries", []):  # where the AI suite's decision timing starts
        found = re.search(rf"^([0-9A-F]{{4}}) .*\]\s+{label}\s", listing, re.M)
        if not found:
            raise ArtworkError(f"label {label} not found in the listing")
        entries[label] = f"${found.group(1)}"
    report = {**({"decision_entries": entries} if entries else {}),
              "loader_and_table": {"start": f"${start:04X}", "end": f"${used_end - 1:04X}", "bytes": used_end - start},
              "slots": {f"${name:02X}": data.hex() for name, data in slots.items()},
              "free_after": {"start": f"${used_end:04X}", "end": f"${end - 1:04X}", "bytes": end - used_end}}
    return original, changes, report, listing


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
    extra = {"built_at": now.isoformat(timespec="seconds"), "base_build": spec["base_build"], "eyes": report}
    result = artwork.assemble({**spec, "spec_id": output.name}, changes, {}, extra, output, colors.ARCHIVE)
    (output / "eyes.lst").write_text(listing)
    artwork.record_history(result, extra["built_at"], spec["history_note"])
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("import", "check", "build"))
    parser.add_argument("--spec", type=Path, default=SPEC)
    parser.add_argument("--output-parent", type=Path, default=artwork.EXPERIMENTS)
    args = parser.parse_args()
    spec = json.loads(args.spec.read_text())
    try:
        if args.action == "import":
            print(json.dumps(import_art(spec), indent=2))
            return 0
        if args.action == "check":
            print(json.dumps(declared(spec)[2], indent=2))
            return 0
        result = build(args.output_parent.resolve(), args.spec.resolve())
    except (ArtworkError, OSError, colors.VariableRelocationError, artwork.shared.ExperimentError,
            rom_remapper.SemanticBuildError) as error:
        parser.exit(2, f"eyes error: {error}\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("members", "changed_bytes")}, indent=2))
    print(f'\nPlay:\ncd {ROOT} && mame babypac -rompath "{result["output_directory"]}/mame-roms" -window -skip_gameinfo')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
