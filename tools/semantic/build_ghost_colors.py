#!/usr/bin/env python3
"""Build the Prompt 0026 individual-ghost-color ROM set from the canonical image.

Uses the production remapper's fixed-size replacement path through a derived
profile. The canonical specification and its stock/classic_plus/dx profiles are
read, never changed.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_sat_accessor_relocation as shared  # noqa: E402
import mc6809_decoder as decoder  # noqa: E402
import reference_discovery as discovery  # noqa: E402
import rom_remapper  # noqa: E402
from build_variable_relocation import VariableRelocationError, publish  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SEMANTIC_SPEC = ROOT / "specs/semantic/vidiot_set1.json"
TABLE_SPEC = ROOT / "specs/semantic/experiments/0025_variable_setup_dispatch.json"
SPEC = ROOT / "specs/semantic/experiments/0026_individual_ghost_colors.json"
ARCHIVE = ROOT / "roms/babypac.zip"
OUTPUT = ROOT / "artifacts/semantic/experiments/0026-individual-ghost-colors"
BASE = 0x8000
WRITE_ENTRIES = {0xBC66, 0xA016}  # $A016 is a JMP vector to $BC66.
GHOST_COLOR_OFFSETS = {0x03, 0x07, 0x0B, 0x0F}


class GhostColorError(RuntimeError):
    """A fail-closed 0026 build error."""


def number(value: str) -> int:
    return int(value, 0)


def sat_writers(image: bytes, instructions: dict[int, decoder.Instruction]) -> list[dict[str, Any]]:
    """List every call of the SAT byte writer with its immediate offset and value.

    B is read from the instruction immediately before the call. A caller that does
    not load B there is reported with ``offset`` None and must be reviewed.
    """
    previous = {item.end: item for item in instructions.values()}
    found = []
    for item in sorted(instructions.values(), key=lambda entry: entry.address):
        if item.target not in WRITE_ENTRIES or item.address in WRITE_ENTRIES:
            continue
        raw = lambda entry: image[entry.address - BASE:entry.end - BASE]
        before = previous.get(item.address)
        offset = value = None
        if before and raw(before)[0] == 0xC6:
            offset = raw(before)[1]
            load = previous.get(before.address)
            if load and raw(load)[0] == 0x86:
                value = raw(load)[1]
        found.append({"call": item.address, "offset": offset, "immediate": value})
    return found


def check_writers(spec: dict[str, Any], writers: list[dict[str, Any]], original: bool) -> None:
    """Every ghost-color call must be a declared one with the expected immediate."""
    expected: dict[int, tuple[int, int | None]] = {}
    for group in [*spec["special_writers"].values(), *spec["other_writers"].values()]:
        for call, (address, value) in group.items():
            expected[number(call)] = (number(address) & 0xFF, number(value) if value else None)
    for state, group in spec["normal_writers"].items():
        for call, address in group.items():
            ghost = next(item for item in spec["ghosts"] if item["sat_color"] == address)
            value = number(ghost["original"][state] if original else ghost["color"])
            expected[number(call)] = (number(address) & 0xFF, value)
    unresolved = {item["call"] for item in writers if item["offset"] is None}
    if unresolved != {number(call) for call in spec["computed_offset_writers"]}:
        raise GhostColorError(f"unreviewed computed SAT offsets: {unresolved}")
    # Flashing writers fall through with $0E; a branch re-enters them with $04.
    actual = {item["call"]: (item["offset"], item["immediate"])
              for item in writers if item["offset"] in GHOST_COLOR_OFFSETS}
    if actual != expected:
        raise GhostColorError(f"ghost color writers differ from the reviewed list: "
                              f"{sorted(map(str, set(actual.items()) ^ set(expected.items())))}")


def replacements(spec: dict[str, Any], image: bytes) -> list[dict[str, Any]]:
    """One-byte replacements for every color operand whose value must change."""
    result = []
    for ghost in spec["ghosts"]:
        for state in ("spawn", "after_fright", "respawn"):
            address, before = number(ghost[state]), number(ghost["original"][state])
            observed = image[address - BASE]
            if observed != before:
                raise GhostColorError(f"{address:04X}: expected {before:02X}, found {observed:02X}")
            if observed & 0xF0:
                raise GhostColorError(f"{address:04X}: non-color attribute bits are set")
            after = number(ghost["color"])
            if after == before:
                continue  # Pippy and Dinky already have the requested colors.
            result.append(_replacement(
                spec, address, before, after, "modified", f"{ghost['name'].upper()}_COLOR_{state.upper()}",
                f"{ghost['name']} (ghost {ghost['index']}) {state} color; attribute bits 4-7 stay zero."))
    return result


def _replacement(spec: dict[str, Any], address: int, before: int, after: int,
                 classification: str, symbol: str, rationale: str) -> dict[str, Any]:
    place = {"cpu": "vidiot_mc6809", "address_space": "program",
             "start": f"0x{address:04X}", "end_exclusive": f"0x{address + 1:04X}"}
    return {"id": symbol.lower(), "semantic_symbol": symbol, "classification": classification,
            "feature_id": spec["feature_id"], "rationale": rationale,
            "original": place, "destination": place, "expected_hex": f"{before:02x}",
            "source": {"kind": "inline_hex", "hex": f"{after:02x}"}}


def checksum_replacements(spec: dict[str, Any], semantic: dict[str, Any], original: bytes,
                          changes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep each 8 KiB member's additive sum at $FF, as the reset self-test requires."""
    changed = bytearray(original)
    for item in changes:
        changed[number(item["original"]["start"]) - BASE] = int(item["source"]["hex"], 16)
    result = []
    for member in semantic["members"]:
        start, size = number(member["image_offset"]), int(member["size"])
        if sum(original[start:start + size]) & 0xFF != 0xFF:
            raise GhostColorError(f"{member['socket']}: original checksum is not $FF")
        total = sum(changed[start:start + size]) & 0xFF
        if total == 0xFF:
            continue
        address = BASE + start
        if f"0x{address:04X}" not in spec["checksum_bytes"]:
            raise GhostColorError(f"{member['socket']}: no reviewed checksum byte")
        before = original[start]
        result.append(_replacement(
            spec, address, before, (before + 0xFF - total) & 0xFF, "re-encoded",
            f"{member['socket']}_CHECKSUM_COMPENSATION",
            "Additive ROM-member checksum byte for the original $E032-$E06D self-test."))
    return result


def build(output_path: Path = OUTPUT, archive: Path = ARCHIVE) -> dict[str, Any]:
    semantic = rom_remapper.read_json(SEMANTIC_SPEC)
    rom_remapper.validate_spec(semantic)
    spec = rom_remapper.read_json(SPEC)
    original, members, archive_hash = rom_remapper.load_archive(semantic, archive)

    tables = discovery.load_tables(original, BASE, rom_remapper.read_json(TABLE_SPEC)["dispatch_tables"])
    instructions = discovery.traverse(original, BASE, tables)
    check_writers(spec, sat_writers(original, instructions), original=True)
    template = number(spec["template"]["start"])
    users = [address for address, item in instructions.items()
             if item.target is not None and template <= item.target < template + 40]
    loads = [address for address in range(BASE, 0xFFFF)
             if template <= discovery.word(original, BASE, address) < template + 40
             and address - 1 in instructions and instructions[address - 1].end == address + 2]
    if loads != [number(spec["template"]["loaded_by"]) + 1] or any(
            address != number(spec["template"]["loaded_by"]) for address in users):
        raise GhostColorError(f"spawn template has another user: {users} {loads}")

    changes = replacements(spec, original)
    changes += checksum_replacements(spec, semantic, original, changes)
    derived = json.loads(json.dumps(semantic))
    derived["profiles"][spec["profile"]] = {
        "inherits": "stock", "description": spec["description"],
        "features": [spec["feature_id"]], "planned_features": [], "replacements": changes}

    digest = rom_remapper.sha256_bytes
    sources = {name: digest((ROOT / name).read_bytes()) for name in (
        "tools/semantic/rom_remapper.py", "tools/semantic/build_ghost_colors.py",
        "specs/semantic/vidiot_set1.json",
        "specs/semantic/experiments/0026_individual_ghost_colors.json")}
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".0026-stage-", dir=output_path.parent) as work:
        derived_path = Path(work) / "derived_spec.json"
        derived_path.write_bytes(rom_remapper.json_bytes(derived))
        rom_remapper.build_profile(derived_path, archive, Path(work), spec["profile"],
                                   "see source_sha256 in experiment_audit.json")
        stage = Path(work) / spec["profile"]
        stage.chmod(0o755)
        output = (stage / "video_8000.bin").read_bytes()
        after = discovery.traverse(output, BASE, tables)
        if {a: (i.end, i.target, i.cycles) for a, i in after.items()} != {
                a: (i.end, i.target, i.cycles) for a, i in instructions.items()}:
            raise GhostColorError("instruction boundaries, targets or cycles changed")
        check_writers(spec, sat_writers(output, after), original=False)
        built = {name: (stage / "roms" / name).read_bytes() for name in members}
        if any(sum(data) & 0xFF != 0xFF for data in built.values()):
            raise GhostColorError("a built member does not sum to $FF")
        shutil.copyfile(derived_path, stage / "derived_spec.json")
        shared._write_mame_archive(archive, stage / "mame-roms/babypac.zip", built)
        audit = {
            "spec_id": spec["spec_id"], "source_sha256": sources, "archive_sha256": archive_hash,
            "input_sha256": digest(original), "output_sha256": digest(output),
            "mame_archive_sha256": digest((stage / "mame-roms/babypac.zip").read_bytes()),
            "changes": [{"address": f"0x{BASE + index:04X}", "before": f"0x{a:02X}", "after": f"0x{b:02X}"}
                        for index, (a, b) in enumerate(zip(original, output)) if a != b],
            "declared_changes": len(changes),
            "instructions_unchanged_in_length_target_and_cycles": len(after),
            "members": [{"socket": item["socket"], "filename": item["filename"],
                         "output_sha256": digest(built[item["filename"]]),
                         "byte_identical": built[item["filename"]] == members[item["filename"]],
                         "additive_checksum": "0xFF"} for item in semantic["members"]],
        }
        if len(audit["changes"]) != len(changes):
            raise GhostColorError("physical differences are not all declared")
        (stage / "experiment_audit.json").write_bytes(rom_remapper.json_bytes(audit))
        status = publish(stage, output_path)
    return {"output_directory": str(output_path), "status": status, **audit}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    args = parser.parse_args()
    try:
        result = build(args.output.resolve(), args.archive.resolve())
    except (GhostColorError, VariableRelocationError, discovery.DiscoveryError,
            shared.ExperimentError, rom_remapper.SemanticBuildError) as exc:
        parser.exit(2, f"0026 build error: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
