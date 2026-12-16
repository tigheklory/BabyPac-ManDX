#!/usr/bin/env python3
"""Build and independently audit the Prompt 0025 variable-length original-ROM relocation.

Pipeline: load evidence -> traverse code -> discover references -> prove replacement
equivalence -> relocate with the existing engine -> re-encode member checksums ->
verify with three independent checks (control-flow isomorphism, LWASM, F9DASM).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Any

import build_sat_accessor_relocation as shared
import mc6809_relocator as relocator
import reference_discovery as discovery
import rom_remapper
from mc6809_decoder import Instruction, decode


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SEMANTIC_SPEC = ROOT / "specs/semantic/vidiot_set1.json"
DEFAULT_SPEC = ROOT / "specs/semantic/experiments/0025_variable_setup_dispatch.json"
DEFAULT_ARCHIVE = ROOT / "roms/babypac.zip"
DEFAULT_OUTPUT = ROOT / "artifacts/semantic/experiments/0025-variable-setup-dispatch"
TOOL_SOURCES = (
    "build_variable_relocation.py", "reference_discovery.py", "mc6809_decoder.py",
    "mc6809_relocator.py", "build_sat_accessor_relocation.py", "rom_remapper.py",
)


class VariableRelocationError(RuntimeError):
    """Fail-closed experimental build error."""


hexa = relocator.hex_addr
integer = relocator.parse_int


def _tool(name: str) -> Path:
    candidates = sorted((ROOT / ".tools").glob(f"*/bin/{name}"))
    found = str(candidates[0]) if candidates else shutil.which(name)
    if not found:
        raise VariableRelocationError(f"{name} is required")
    return Path(found)


def _run(command: list[str]) -> None:
    result = subprocess.run(command, check=False, capture_output=True, text=True)
    if result.returncode:
        raise VariableRelocationError(f"{Path(command[0]).name} failed: {result.stderr.strip()}")


def prove_equivalence(
    spec: dict[str, Any], original: bytes, base: int,
    instructions: dict[int, Instruction],
) -> list[dict[str, Any]]:
    """Prove each replacement from decoded instructions, not from its rationale."""
    results = []
    replaced = {address for item in spec["replacements"]
                for address in range(integer(item["original_start"]),
                                     integer(item["original_end_exclusive"]))}
    for item in spec["replacements"]:
        start = integer(item["original_start"])
        end = integer(item["original_end_exclusive"])
        new_bytes = bytes.fromhex(item["replacement_hex"])
        old, cursor = [], start
        while cursor < end:
            if cursor not in instructions:
                raise VariableRelocationError(f"{item['id']} does not cover verified instructions")
            old.append(instructions[cursor])
            cursor = old[-1].end
        new = decode(new_bytes, start, start)
        if cursor != end or new.size != len(new_bytes):
            raise VariableRelocationError(f"{item['id']} splits an instruction")
        if item["equivalence"] == "index_offset_widening":
            before = old[0]
            if len(old) != 1 or before.mode != "indexed" or before.postbyte & 0x80:
                raise VariableRelocationError(f"{item['id']} is not a 5-bit indexed instruction")
            offset = before.postbyte & 0x1F
            offset -= 32 if offset & 0x10 else 0
            if (new.raw[:new.operand_offset - 1] != before.raw[:before.operand_offset - 1]
                    or new.postbyte & 0x9F != 0x88
                    or new.postbyte & 0x60 != before.postbyte & 0x60
                    or int.from_bytes(new.raw[-1:], "big", signed=True) != offset):
                raise VariableRelocationError(f"{item['id']} changes the opcode, register or offset")
            delta = new.cycles - before.cycles
            proof = "same opcode, index register and constant offset; only the offset encoding differs"
        elif item["equivalence"] == "tail_merge":
            tail = integer(item["tail_start"])
            size = end - start
            tail_range = set(range(tail, tail + size))
            relocations = item.get("relocations", [])
            if (original[tail - base:tail - base + size] != original[start - base:end - base]
                    or tail not in instructions or not old[-1].ends_flow
                    or any(step.target is not None for step in old)
                    or tail_range & replaced
                    or new.mnemonic != "BRA" or len(relocations) != 1
                    or integer(relocations[0]["target"]) != tail):
                raise VariableRelocationError(f"{item['id']} is not an identical terminal tail")
            delta = new.cycles
            proof = "branches, without touching registers, flags or stack, to identical instructions"
        else:
            raise VariableRelocationError(f"unsupported equivalence proof: {item['equivalence']}")
        results.append({
            "replacement_id": item["id"], "equivalence": item["equivalence"], "proof": proof,
            "original_bytes": original[start - base:end - base].hex(),
            "size_delta": len(new_bytes) - (end - start), "cycle_delta_per_execution": delta,
        })
    return results


def verify_isomorphism(
    original: bytes, output: bytes, base: int, result: relocator.RelocationResult,
    before: dict[int, Instruction], tables: list[discovery.DispatchTable],
    moved_tables: list[discovery.DispatchTable],
) -> dict[str, int]:
    """Re-traverse the output and compare the whole program with the original."""
    def move(address: int) -> int:
        return relocator.new_target_offset(address, result.shifts)

    for old, new in zip(tables, moved_tables, strict=True):
        if tuple(move(target) for target in old.targets) != new.targets:
            raise VariableRelocationError(f"dispatch table {old.identifier} targets differ")
    after = discovery.traverse(output, base, moved_tables)
    replaced = {address for item in result.replacements
                for address in range(item.original_start, item.original_end)}
    expected = set()
    for address, item in before.items():
        if address in replaced:
            continue
        destination = move(address)
        expected.add(destination)
        twin = after.get(destination)
        if twin is None or (item.mnemonic, item.mode, item.cycles, item.postbyte, item.size,
                            item.target_kind) != (
                twin.mnemonic, twin.mode, twin.cycles, twin.postbyte, twin.size, twin.target_kind):
            raise VariableRelocationError(f"instruction {address:04X} changed at {destination:04X}")
        if item.target is None:
            if item.raw != twin.raw:
                raise VariableRelocationError(f"operand changed at {address:04X}")
        elif twin.target != (move(item.target) if item.target >= base else item.target):
            raise VariableRelocationError(f"target of {address:04X} was not preserved")
    new_code = {move(item.original_start) for item in result.replacements}
    if set(after) != expected | new_code:
        raise VariableRelocationError("output reaches code absent from the original program")
    return {"original_instructions": len(before), "output_instructions": len(after),
            "matched_instructions": len(expected), "replacement_instructions": len(new_code)}


def lwasm_check(
    original: bytes, output: bytes, base: int, references: list[dict[str, Any]],
    replacements: list[dict[str, Any]], checksum_addresses: set[int], work: Path,
) -> None:
    """Have LWASM lay out and encode the same program from labels, independently."""
    statements: dict[int, tuple[int, list[str]]] = {}
    labels = set()
    mnemonics = {}
    for item in references:
        source = integer(item["source"])
        if item["type"] == "dispatch_table16":
            targets = [integer(entry["address"]) for entry in item["targets"]]
            labels.update(targets)
            statements[source] = (2 * len(targets), [f"fdb L{target:04X}" for target in targets])
            continue
        decoded = decode(original, base, source)
        target = integer(item["target"])
        labels.add(target)
        mnemonics[source] = decoded.mnemonic
        prefix = {"immediate16": "#", "extended": ">"}.get(decoded.target_kind, "")
        if decoded.target_kind not in {"immediate16", "extended", "branch8", "branch16"}:
            raise VariableRelocationError(f"no LWASM form for {decoded.target_kind}")
        statements[source] = (decoded.size, [f"{decoded.mnemonic.lower()} {prefix}L{target:04X}"])
    for item in replacements:
        start = integer(item["original_start"])
        statements[start] = (integer(item["original_end_exclusive"]) - start, item["assembly"])
        labels.update(integer(entry["target"]) for entry in item.get("relocations", []))
    lines = [f"        org ${base:04X}"]
    address = base
    while address < base + len(original):
        if address in labels:
            lines.append(f"L{address:04X}")
        if address in statements:
            size, body = statements[address]
            if any(inner in labels for inner in range(address + 1, address + size)):
                raise VariableRelocationError(f"label inside statement {address:04X}")
            lines.extend(f"        {line}" for line in body)
            address += size
        else:
            lines.append(f"        fcb ${original[address - base]:02X}")
            address += 1
    source_path, binary = work / "check.asm", work / "check.bin"
    source_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    _run([str(_tool("lwasm")), "--6809", "--format=raw", f"--output={binary}", str(source_path)])
    assembled = binary.read_bytes()
    different = {base + index for index, pair in enumerate(zip(assembled, output, strict=True))
                 if pair[0] != pair[1]}
    if different != checksum_addresses:
        raise VariableRelocationError(f"LWASM disagrees at {[hexa(item) for item in sorted(different)]}")


def f9dasm_check(
    binary: Path, listing: Path, base: int, instructions: dict[int, Instruction],
    window: tuple[int, int],
) -> int:
    """Require F9DASM to decode every verified instruction in the window identically."""
    start, end = window
    _run([str(_tool("f9dasm")), "-offset", f"{base:X}", "-begin", f"{start:X}", "-end",
          f"{end - 1:X}", "-out", str(listing), str(binary)])
    text = listing.read_text(encoding="utf-8").replace(str(binary), "video_8000.bin")
    listing.write_text(text, encoding="utf-8")
    decoded = {int(match[1], 16): bytes.fromhex(match[2]) for match in
               re.finditer(r";([0-9A-F]{4}): ((?:[0-9A-F]{2} )+)", text)}
    checked = 0
    for address, item in instructions.items():
        if start <= address and item.end <= end:
            if decoded.get(address) != item.raw:
                raise VariableRelocationError(f"F9DASM disagrees at {address:04X}")
            checked += 1
    return checked


def build_mappings(
    result: relocator.RelocationResult, checksum_repairs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Refine the engine's layout ranges so re-encoded bytes have their own records."""
    marks: dict[int, tuple[int, str, str]] = {}
    for item in result.repair_log:
        if item["status"] == "repaired":
            marks[integer(item["source_original"])] = (
                len(item["original_bytes"]) // 2, item["reference_id"],
                f"Reference re-encoded for semantic target {item['target_original']}, "
                f"now at {item['target_destination']}.")
    for item in checksum_repairs:
        marks[item["source_original"]] = (
            1, item["reference_id"], "Additive ROM-member checksum byte for the reset self-test.")
    used = set()
    mappings = []
    for layout in result.mappings:
        if layout["classification"] == "replaced":
            mappings.append(layout)
            continue
        start = integer(layout["original"]["start"])
        end = integer(layout["original"]["end_exclusive"])
        shift = integer(layout["destination"]["start"]) - start
        cursor = start
        for source in sorted(address for address in marks if start <= address < end):
            size, identifier, rationale = marks[source]
            if source < cursor or source + size > end:
                raise VariableRelocationError(f"overlapping re-encoded range at {source:04X}")
            if cursor < source:
                mappings.append(relocator._simple_mapping(
                    cursor, source, cursor + shift, layout["classification"],
                    f"ORIGINAL_{cursor:04X}_{source:04X}", layout["feature_id"], layout["rationale"]))
            mappings.append(relocator._simple_mapping(
                source, source + size, source + shift, "re-encoded", f"REENCODED_{source:04X}",
                "0025_variable_setup_dispatch", rationale, mapping_id=f"reference:{identifier}"))
            used.add(source)
            cursor = source + size
        if cursor < end:
            mappings.append(relocator._simple_mapping(
                cursor, end, cursor + shift, layout["classification"],
                f"ORIGINAL_{cursor:04X}_{end:04X}", layout["feature_id"], layout["rationale"]))
    if used != set(marks):
        raise VariableRelocationError("a re-encoded range has no layout mapping")
    return mappings


def account_bytes(
    original: bytes, output: bytes, base: int, mappings: list[dict[str, Any]],
    semantic_spec: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Describe every destination byte and the fate of every original byte."""
    destination_records: list[dict[str, Any]] = []
    original_records: list[dict[str, Any]] = []
    counts: dict[str, int] = {}

    def place(address: int) -> dict[str, str]:
        member, offset = shared._member_at(semantic_spec, address)
        return {"cpu_address": hexa(address), "member": member["filename"],
                "member_offset": hexa(offset)}

    for item in mappings:
        start, end = (integer(item["original"][key]) for key in ("start", "end_exclusive"))
        new_start, new_end = (integer(item["destination"][key]) for key in ("start", "end_exclusive"))
        kind = item["classification"]
        for index in range(max(end - start, new_end - new_start)):
            source = start + index if start + index < end else None
            destination = new_start + index if new_start + index < new_end else None
            old = original[source - base] if source is not None else None
            new = output[destination - base] if destination is not None else None
            status = kind
            if kind == "replaced":
                status = "inserted" if source is None else (
                    "removed" if destination is None else
                    ("replaced" if old != new else "replaced_same_value"))
            elif kind in {"unchanged", "relocated"} and old != new:
                raise VariableRelocationError(f"preserved byte {source:04X} changed")
            elif kind == "unchanged" and source != destination:
                raise VariableRelocationError(f"unchanged byte {source:04X} moved")
            counts[status] = counts.get(status, 0) + 1
            common = {"status": status, "mapping_id": item["mapping_id"]}
            if destination is not None:
                destination_records.append({
                    **common, "destination": place(destination), "output_byte": f"{new:02X}",
                    "original": place(source) if source is not None else None,
                    "original_byte": f"{old:02X}" if old is not None else None})
            if source is not None:
                original_records.append({
                    **common, "original": place(source), "original_byte": f"{old:02X}",
                    "destination": place(destination) if destination is not None else None})
    expected = [hexa(base + index) for index in range(len(original))]
    for records, key in ((destination_records, "destination"), (original_records, "original")):
        records.sort(key=lambda record: integer(record[key]["cpu_address"]))
        if [record[key]["cpu_address"] for record in records] != expected:
            raise VariableRelocationError(f"{key} byte coverage is not exact")
    differing = [base + index for index, pair in enumerate(zip(original, output, strict=True))
                 if pair[0] != pair[1]]
    by_destination = {integer(record["destination"]["cpu_address"]): record
                      for record in destination_records}
    unaccounted = [address for address in differing
                   if by_destination[address]["status"] == "unchanged"]
    if unaccounted:
        raise VariableRelocationError("output differs inside unchanged ranges")
    return destination_records, original_records, {
        "input_bytes": len(original), "input_accounted_bytes": len(original_records),
        "output_bytes": len(output), "output_accounted_bytes": len(destination_records),
        "gaps": [], "overlaps": [], "byte_status_counts": dict(sorted(counts.items())),
        "physically_different_bytes": len(differing),
        "unaccounted_output_differences": 0,
    }


def _tree(root: Path) -> dict[str, bytes]:
    return {path.relative_to(root).as_posix(): path.read_bytes()
            for path in sorted(root.rglob("*")) if path.is_file()}


def publish(stage: Path, output_path: Path) -> str:
    """Publish once. An existing build may only be reproduced, never replaced."""
    if output_path.exists():
        if _tree(stage) != _tree(output_path):
            raise VariableRelocationError(
                f"{output_path} exists with different content; choose a new --output")
        return "reproduced_identically"
    stage.rename(output_path)
    return "created"


def build(
    semantic_spec_path: Path, spec_path: Path, archive_path: Path, output_path: Path,
) -> dict[str, Any]:
    semantic_spec = rom_remapper.read_json(semantic_spec_path)
    rom_remapper.validate_spec(semantic_spec)
    spec = rom_remapper.read_json(spec_path)
    original, archive_members, archive_hash = rom_remapper.load_archive(semantic_spec, archive_path)
    base = integer(spec["input"]["cpu_start"])
    digest = relocator.sha256_bytes
    if digest(original) != spec["input"]["sha256"]:
        raise VariableRelocationError("input image hash precondition failed")

    window = (min(integer(item["original_start"]) for item in spec["replacements"]),
              max(integer(item["original_end_exclusive"]) for item in spec["replacements"]))
    tables = discovery.load_tables(original, base, spec["dispatch_tables"])
    instructions = discovery.traverse(original, base, tables)
    references, inventory = discovery.discover(
        original, base, window, instructions, tables, spec["reviewed_non_references"])
    ghidra = discovery.check_ghidra(
        shared._load_xrefs(ROOT / spec["ghidra_xrefs"]), window, instructions, tables)
    if inventory["summary"] != spec["expected_inventory"]:
        raise VariableRelocationError(
            "reference inventory changed: " + json.dumps(inventory["summary"], sort_keys=True))
    equivalence = prove_equivalence(spec, original, base, instructions)

    engine_fields = {"id", "original_start", "original_end_exclusive", "expected_hex",
                     "replacement_hex", "semantic_symbol", "feature_id", "rationale", "relocations"}
    engine_spec = {
        "schema_version": relocator.SCHEMA_VERSION,
        "spec_id": spec["spec_id"], "profile": spec["profile"],
        "image": {
            "cpu": spec["input"]["cpu"], "address_space": spec["input"]["address_space"],
            "cpu_start": spec["input"]["cpu_start"],
            "cpu_end_exclusive": spec["input"]["cpu_end_exclusive"],
            "sha256": spec["input"]["sha256"], "fixed_output_size": True,
            # Established above for this window only; discovery raises otherwise.
            "reference_inventory_complete": True,
            "reference_inventory_evidence": [
                "reference_inventory.json: all word and relative candidates classified",
                f"Ghidra agreement: {json.dumps(ghidra, sort_keys=True)}"],
        },
        "replacements": [{key: value for key, value in item.items() if key in engine_fields}
                         for item in spec["replacements"]],
        "fixed_ranges": spec["fixed_ranges"],
        "references": references,
    }
    result = relocator.relocate_image(original, engine_spec)
    output, checksum_repairs = shared._repair_member_checksums(
        original, result.output, base, semantic_spec, spec["integrity_repair"], [])
    checksum_addresses = {item["source_original"] for item in checksum_repairs}
    covered = {address for item in instructions.values() for address in range(item.address, item.end)}
    if checksum_addresses & covered or any(
            item.target in checksum_addresses for item in instructions.values()):
        raise VariableRelocationError("a checksum byte is used by verified code")

    def moved(address: int) -> int:
        return relocator.new_target_offset(address, result.shifts)

    moved_tables = [discovery.DispatchTable(
        table.identifier, moved(table.start),
        tuple(discovery.word(output, base, moved(table.start) + 2 * index)
              for index in range(len(table.targets))),
        moved(table.dispatch_site)) for table in tables]
    isomorphism = verify_isomorphism(
        original, output, base, result, instructions, tables, moved_tables)
    mappings = build_mappings(result, checksum_repairs)
    relocator._coverage(mappings, len(original), len(output))
    destination_records, original_records, coverage = account_bytes(
        original, output, base, mappings, semantic_spec)

    tool_hashes = {name: digest((ROOT / "tools/semantic" / name).read_bytes())
                   for name in TOOL_SOURCES}
    metadata = {
        "spec_id": spec["spec_id"], "spec_sha256": digest(spec_path.read_bytes()),
        "profile": spec["profile"],
        # Content hashes, unlike HEAD, keep a rebuild after a commit reproducible.
        "source_commit": "see tool_sha256", "tool_sha256": tool_hashes,
        "input_sha256": digest(original), "output_sha256": digest(output),
    }
    for item in mappings:
        for endpoint in (item["original"], item["destination"]):
            endpoint.update(cpu=spec["input"]["cpu"], address_space=spec["input"]["address_space"])

    built, members = {}, []
    for member in semantic_spec["members"]:
        offset, name = integer(member["image_offset"]), member["filename"]
        built[name] = output[offset:offset + int(member["size"])]
        members.append({"socket": member["socket"], "filename": name,
                        "input_sha256": digest(archive_members[name]),
                        "output_sha256": digest(built[name]),
                        "additive_checksum": f"0x{sum(built[name]) & 0xFF:02X}",
                        "byte_identical": archive_members[name] == built[name]})

    output_path.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".0025-stage-", dir=output_path.parent))
    try:
        stage.chmod(0o755)
        (stage / "roms").mkdir()
        (stage / "video_8000.bin").write_bytes(output)
        for name, data in built.items():
            (stage / "roms" / name).write_bytes(data)
        shared._write_mame_archive(archive_path, stage / "mame-roms/babypac.zip", built)
        with tempfile.TemporaryDirectory() as work:
            lwasm_check(original, output, base, references, spec["replacements"],
                        checksum_addresses, Path(work))
        after = discovery.traverse(output, base, moved_tables)
        f9_count = f9dasm_check(stage / "video_8000.bin", stage / "relocated_f9dasm.asm",
                                base, after, window)

        def write(name: str, value: Any) -> None:
            (stage / name).write_bytes(shared._json_bytes(value))

        def lines(name: str, records: list[dict[str, Any]]) -> None:
            (stage / name).write_text("".join(
                json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n"
                for record in records), encoding="utf-8")

        common = {"schema_version": "bpdx.generated-address-map.v1", "build": metadata,
                  "coverage": coverage}
        write("forward_map.json", {**common, "direction": "forward", "mappings": mappings})
        write("reverse_map.json", {**common, "direction": "reverse", "mappings": sorted(
            mappings, key=lambda item: integer(item["destination"]["start"]))})
        lines("byte_provenance.jsonl", destination_records)
        lines("original_byte_disposition.jsonl", original_records)
        write("engine_spec.json", engine_spec)
        write("reference_inventory.json", inventory)
        write("reference_repairs.json", {
            "repairs": result.repair_log, "replacement_references": result.replacement_log})
        write("integrity_repairs.json", {"repairs": [
            {**item, "source_original": hexa(item["source_original"])} for item in checksum_repairs]})
        write("differences.json", {"build": metadata, "summary": coverage,
                                   "ranges": shared._difference_ranges(original, output, base)})
        statuses: dict[str, int] = {}
        for item in result.repair_log:
            key = f"{item['type']}:{item['status']}"
            statuses[key] = statuses.get(key, 0) + 1
        audit = {
            "build": metadata, "archive_sha256": archive_hash, "coverage": coverage,
            "shifts": [{"after_original": hexa(address), "delta": delta}
                       for address, delta in result.shifts],
            "inventory": inventory["summary"], "ghidra_agreement": ghidra,
            "equivalence": equivalence, "reference_results": dict(sorted(statuses.items())),
            "replacement_references": len(result.replacement_log),
            "checksum_repairs": len(checksum_repairs), "members": members,
            "independent_checks": {"control_flow_isomorphism": isomorphism,
                                   "lwasm_full_image_match_except_checksum_bytes": True,
                                   "f9dasm_window_instructions_matched": f9_count},
        }
        write("audit.json", audit)
        write("manifest.json", {"build": metadata, "archive_sha256": archive_hash,
                                "artifact_sha256": {name: digest(data)
                                                    for name, data in _tree(stage).items()}})
        status = publish(stage, output_path)
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    return {"output_directory": str(output_path), "status": status, **audit}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--semantic-spec", type=Path, default=DEFAULT_SEMANTIC_SPEC)
    parser.add_argument("--spec", type=Path, default=DEFAULT_SPEC)
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    try:
        result = build(args.semantic_spec.resolve(), args.spec.resolve(),
                       args.archive.resolve(), args.output.resolve())
    except (VariableRelocationError, discovery.DiscoveryError, shared.ExperimentError,
            relocator.RelocationError, rom_remapper.SemanticBuildError) as exc:
        parser.exit(2, f"0025 relocation error: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
