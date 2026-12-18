#!/usr/bin/env python3
"""Build the Prompt 0032 Namco ghost AI into a numbered, date-stamped ROM set.

The base (maze-artwork-build-02 unless the spec names another maze spec and base) is
recomputed from tracked sources. The assembly source's
blocks are packed into reclaimed areas listed in specs/ai/0032_namco_ai.json; each area's
unused remainder becomes $FF. Nothing outside those areas, the hook and the checksum bytes
changes, and the build checks that.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/graphics"))
import build_ghost_artwork as artwork  # noqa: E402
import build_maze_artwork as maze  # noqa: E402
from build_ghost_artwork import BASE, ArtworkError, colors, number, rom_remapper  # noqa: E402

SPEC = ROOT / "specs/ai/0032_namco_ai.json"
LWASM = ROOT / ".tools/lwtools-4.25/bin/lwasm"


def blocks(source: str) -> list[tuple[str, str]]:
    parts = re.split(r"^;; block (\w+)\n", source, flags=re.M)
    header, rest = parts[0], parts[1:]
    return [("HEADER", header)] + [(rest[i], rest[i + 1]) for i in range(0, len(rest), 2)]


def assemble(text: str) -> tuple[dict[int, int], str]:
    """Assemble to Intel hex; return address -> byte and the listing."""
    with tempfile.TemporaryDirectory() as directory:
        src, out, lst = (Path(directory) / name for name in ("a.asm", "a.hex", "a.lst"))
        src.write_text(text)
        result = subprocess.run([str(LWASM), "--6809", "--format=ihex", f"--output={out}", f"--list={lst}", str(src)],
                                capture_output=True, text=True)
        if result.returncode:
            raise ArtworkError("assembly failed:\n" + result.stdout + result.stderr)
        data = {}
        for line in out.read_text().split():
            raw = bytes.fromhex(line[1:])
            if raw[3] == 0:
                for i, value in enumerate(raw[4:4 + raw[0]]):
                    data[(raw[1] << 8 | raw[2]) + i] = value
        return data, lst.read_text()


def source_text(spec: dict) -> str:
    """The assembly source with the spec's slot and corner symbols in front of its header."""
    defines = "".join(f"{name:<8} equ   {value}\n" for name, value in spec.get("defines", {}).items())
    return defines + (ROOT / spec["source"]).read_text()


def layout(spec: dict, source: str, eyes_only: bool = False) -> tuple[dict[int, int], dict[str, str], str]:
    """Pack blocks into areas (largest first) and assemble everything at its final address.

    eyes_only keeps just the shared eyes routine, to prove that change alone is equivalent."""
    parts = blocks(source)
    if eyes_only:
        parts = [part for part in parts if part[0] in ("HEADER", "SYNTH")]
    trial = parts[0][1] + "".join(f"        org   ${0x1000 + i * 0x400:04X}\n{body}" for i, (_, body) in enumerate(parts[1:]))
    bytes_at, _ = assemble(trial)
    sizes = {name: sum(1 for a in bytes_at if 0x1000 + i * 0x400 <= a < 0x1400 + i * 0x400)
             for i, (name, _) in enumerate(parts[1:])}
    areas = []
    for stub in spec["eyes_stubs"]:
        areas.append([stub["name"], number(stub["start"]) + spec["eyes_stub_size"], number(stub["end"]) + 1])
    if not eyes_only:
        for stub in spec["stubs"]:
            areas.append([stub["name"], number(stub["start"]) + spec["stub_size"], number(stub["end"]) + 1])
        for item in spec["free"]:
            areas.append([item["name"], number(item["start"]), number(item["end"]) + 1])
    placed = {}
    for name in sorted(sizes, key=lambda key: -sizes[key]):
        for area in sorted(areas, key=lambda area: area[2] - area[1]):
            if area[2] - area[1] >= sizes[name]:
                placed[name] = f"{area[0]} ${area[1]:04X}"
                body = dict(parts[1:])[name]
                area.append(f"        org   ${area[1]:04X}\n{body}")
                area[1] += sizes[name]
                break
        else:
            raise ArtworkError(f"block {name} ({sizes[name]} bytes) does not fit any free area")
    text = parts[0][1]
    for stub in spec["eyes_stubs"]:
        text += (f"        org   {stub['start'].replace('0x', '$')}\n        lda   {stub['direction']},u\n"
                 f"        jsr   SYNTH\n        jmp   {stub['commit'].replace('0x', '$')}\n")
    for stub in ([] if eyes_only else spec["stubs"]):
        text += f"        org   {stub['start'].replace('0x', '$')}\n        ldb   #{stub['ghost']}\n        jmp   NAMCO\n"
    if not eyes_only:
        text += f"        org   {spec['hook']['address'].replace('0x', '$')}\n        jsr   FRAME\n        nop\n        nop\n"
    for area in areas:
        text += "".join(area[3:])
    data, listing = assemble("        opt   c\n" + text)
    return data, placed | {"sizes": json.dumps(sizes)}, listing


def ai_changes(spec: dict, original: bytes, base: bytes, eyes_only: bool = False) -> tuple[list[dict], dict, str]:
    data, placed, listing = layout(spec, source_text(spec), eyes_only)
    regions = [(number(s["start"]), number(s["end"]) + 1) for s in spec["eyes_stubs"]]
    if not eyes_only:
        regions += [(number(s["start"]), number(s["end"]) + 1) for s in spec["stubs"]]
        regions += [(number(f["start"]), number(f["end"]) + 1) for f in spec["free"]]
    for item in ([] if eyes_only else spec["patches"]):  # small fixed patches, checked against the original
        at, value = number(item["address"]), bytes.fromhex(item["hex"])
        if original[at - BASE:at - BASE + len(value)].hex() != item["original_hex"]:
            raise ArtworkError(f"${at:04X} is not the expected original bytes")
        for i, byte in enumerate(value):
            data[at + i] = byte
        regions.append((at, at + len(value)))
    hook = number(spec["hook"]["address"])
    if base[hook - BASE:hook - BASE + 5].hex() != spec["hook"]["original_hex"]:
        raise ArtworkError("the hook bytes are not the expected original instructions")
    for address in data:
        inside = any(a <= address < b for a, b in regions) or (not eyes_only and hook <= address < hook + 5)
        if not inside:
            raise ArtworkError(f"assembled byte outside the declared areas at ${address:04X}")
    changes = []
    for start, end in regions + ([] if eyes_only else [(hook, hook + 5)]):
        value = bytes(data.get(a, number(spec["fill"])) for a in range(start, end))
        place = {"cpu": "vidiot_mc6809", "address_space": "program",
                 "start": f"0x{start:04X}", "end_exclusive": f"0x{end:04X}"}
        changes.append({"id": f"namco_ai_{start:04x}", "semantic_symbol": f"NAMCO_AI_{start:04X}",
                        "classification": "modified", "feature_id": spec["feature_id"],
                        "rationale": f"{spec.get('prompt', 'Prompt 0032')} Namco ghost AI, in reclaimed or superseded bytes.",
                        "original": place, "destination": place,
                        "expected_hex": original[start - BASE:end - BASE].hex(), "source": {"kind": "inline_hex", "hex": value.hex()}})
    return changes, placed, listing


def recolor(spec: dict, original: bytes, base_changes: list[dict]) -> list[dict]:
    """Give each slot the color of the personality it now plays: the 0026 color operands are
    regenerated from the 0026 spec with the slot colors from this spec."""
    if "slot_colors" not in spec:
        return base_changes
    source = rom_remapper.read_json(colors.SPEC)
    ghosts = []
    for ghost in source["ghosts"]:
        slot = spec["slot_colors"][str(ghost["index"])]
        ghosts.append({**ghost, "name": slot["name"], "color": slot["color"]})
    regenerated = colors.replacements({**source, "ghosts": ghosts, "feature_id": spec["feature_id"]}, original)
    operands = {number(g[state]) for g in source["ghosts"] for state in ("spawn", "after_fright", "respawn")}
    kept = [c for c in base_changes if number(c["original"]["start"]) not in operands]
    if len(base_changes) - len(kept) != 6:
        raise ArtworkError("the base build does not hold exactly the six 0026 color changes")
    return kept + regenerated


def declared_changes(spec: dict, eyes_only: bool = False) -> tuple[bytes, list[dict], dict, str]:
    """The original image and every change of this AI build (before checksum bytes), recomputed
    from tracked sources, with the placement and the assembler listing."""
    mazes = json.loads((ROOT / spec.get("maze_spec", "specs/graphics/maze_artwork.json")).read_text())
    base_name = spec.get("base_build", "maze-artwork-build-02")
    semantic = rom_remapper.read_json(colors.SEMANTIC_SPEC)
    original, _, _ = rom_remapper.load_archive(semantic, colors.ARCHIVE)
    base_changes = maze.rom_changes(mazes, original, maze_data(mazes, original))
    base = artwork.declared_image(spec, original, base_changes)
    if rom_remapper.sha256_bytes(base) != spec["base_output_sha256"]:
        raise ArtworkError(f"the recomputed base is not {base_name}")
    if not eyes_only:
        base_changes = recolor(spec, original, base_changes)
        base = artwork.declared_image(spec, original, base_changes)
    changes, placed, listing = ai_changes(spec, original, base, eyes_only)
    for item in changes:  # the AI areas must still hold the base build's bytes
        start = number(item["original"]["start"])
        if base[start - BASE:number(item["original"]["end_exclusive"]) - BASE] != original[start - BASE:number(item["original"]["end_exclusive"]) - BASE]:
            raise ArtworkError(f"${start:04X} was already changed by the base build")
    return original, base_changes + changes, placed, listing


def build(parent: Path, eyes_only: bool = False, spec_path: Path = SPEC) -> dict:
    spec = json.loads(spec_path.read_text())
    if eyes_only:
        spec = {**spec, "build_prefix": "eyes-dedup-check-", "profile": "eyes_dedup_check"}
    base_name = spec.get("base_build", "maze-artwork-build-02")
    original, changes, placed, listing = declared_changes(spec, eyes_only)
    identity = rom_remapper.sha256_bytes(artwork.declared_image(spec, original, changes))
    for _, path in artwork.numbered_builds(parent, spec["build_prefix"]):
        audit = path / "build_audit.json"
        if audit.exists() and json.loads(audit.read_text()).get("output_sha256") == identity:
            return {"output_directory": str(path), "status": "unchanged", **json.loads(audit.read_text())}
    now = datetime.now().astimezone()
    output = artwork.next_build(parent, spec["build_prefix"], now)
    extra = {"built_at": now.isoformat(timespec="seconds"), "base_build": base_name, "placement": placed}
    result = artwork.assemble({**spec, "spec_id": output.name}, changes, {}, extra, output, colors.ARCHIVE)
    (output / "namco_ai.lst").write_text(listing)
    if not eyes_only:
        artwork.record_history(result, extra["built_at"], spec.get("history_note", "Namco ghost AI on maze-artwork-build-02"))
    return result


def maze_data(spec: dict, original: bytes) -> dict[int, bytes]:
    return maze.art_data(spec, original)[0]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output-parent", type=Path, default=artwork.EXPERIMENTS)
    parser.add_argument("--spec", type=Path, default=SPEC, help="build spec (default: Prompt 0032)")
    parser.add_argument("--layout-only", action="store_true", help="assemble and report placement without building")
    parser.add_argument("--eyes-only", action="store_true",
                        help="build only the shared eyes routine, for the equivalence replay (not a release)")
    args = parser.parse_args()
    try:
        if args.layout_only:
            spec = json.loads(args.spec.read_text())
            _, placed, listing = layout(spec, source_text(spec))
            print(json.dumps(placed, indent=2))
            return 0
        result = build(args.output_parent.resolve(), args.eyes_only, args.spec.resolve())
    except (ArtworkError, OSError, colors.VariableRelocationError, artwork.shared.ExperimentError,
            rom_remapper.SemanticBuildError) as error:
        parser.exit(2, f"namco ai error: {error}\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("members", "changed_bytes")}, indent=2))
    print(f'\nPlay:\ncd {ROOT} && mame babypac -rompath "{result["output_directory"]}/mame-roms" -window -skip_gameinfo')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
