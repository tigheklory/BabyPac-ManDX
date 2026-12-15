#!/usr/bin/env python3
"""Build and independently audit the Prompt 0019 SAT accessor relocation."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Any
import zipfile

import mc6809_relocator as relocator
import rom_remapper


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SEMANTIC_SPEC = ROOT / "specs/semantic/vidiot_set1.json"
DEFAULT_EXPERIMENT_SPEC = ROOT / "specs/semantic/experiments/0019_sat_accessor_swap.json"
DEFAULT_ARCHIVE = ROOT / "roms/babypac.zip"
DEFAULT_OUTPUT = ROOT / "artifacts/semantic/experiments/0019-sat-accessor-swap"


class ExperimentError(RuntimeError):
    """Fail-closed experimental build error."""


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _hex(value: int) -> str:
    return f"0x{value:04X}"


def _parse_hex_address(value: str) -> int | None:
    value = value.strip()
    if not value or value.upper() in {"NONE", "EXTERNAL"}:
        return None
    try:
        return int(value, 16)
    except ValueError:
        return None


def _git_commit() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, check=False,
        capture_output=True, text=True,
    )
    if result.returncode:
        raise ExperimentError("cannot determine BabyPac-ManDX source commit")
    return result.stdout.strip()


def _write_f9dasm_spot_check(binary: Path, destination: Path) -> None:
    candidates = sorted((ROOT / ".tools").glob("f9dasm-*/bin/f9dasm"))
    command = candidates[0] if candidates else Path(shutil.which("f9dasm") or "")
    if not command or not command.is_file():
        raise ExperimentError("F9DASM is required for the relocated instruction spot-check")
    result = subprocess.run(
        [
            str(command), "-offset", "8000", "-begin", "BC5B", "-end", "BC6E",
            "-out", str(destination), str(binary),
        ],
        cwd=ROOT, check=False, capture_output=True, text=True,
    )
    if result.returncode:
        raise ExperimentError(f"F9DASM relocated spot-check failed: {result.stderr.strip()}")
    destination.write_text(
        destination.read_text(encoding="utf-8").replace(str(binary), "video_8000.bin"),
        encoding="utf-8",
    )


def _load_xrefs(path: Path) -> list[dict[str, Any]]:
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle, delimiter="\t"))
    except OSError as exc:
        raise ExperimentError(f"cannot read Ghidra xrefs {path}: {exc}") from exc
    required = {"source_function", "from", "type", "to", "target_function", "target_symbol"}
    if not rows or not required.issubset(rows[0]):
        raise ExperimentError("Ghidra xref export has an unexpected schema")
    result = []
    for row in rows:
        result.append({
            **row,
            "source_address": _parse_hex_address(row["from"]),
            "target_address": _parse_hex_address(row["to"]),
        })
    return result


def _discover_references(
    image: bytes,
    image_base: int,
    blocks: list[relocator.BlockMove],
    xrefs: list[dict[str, Any]],
    supported_opcodes: dict[int, str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    region_start = min(block.original_start for block in blocks)
    region_end = max(block.original_end for block in blocks)
    region_xrefs = [
        row for row in xrefs
        if row["target_address"] is not None
        and region_start <= row["target_address"] < region_end
    ]
    computed = [row for row in region_xrefs if "COMPUTED" in row["type"].upper()]
    if computed:
        raise ExperimentError(
            f"{len(computed)} unresolved computed Ghidra references target the moved region"
        )

    raw_words: list[dict[str, int]] = []
    for offset in range(len(image) - 1):
        target = (image[offset] << 8) | image[offset + 1]
        if region_start <= target < region_end:
            raw_words.append({"word_address": image_base + offset, "target": target})

    used_xrefs: set[int] = set()
    discoveries: list[dict[str, Any]] = []
    for raw in raw_words:
        word_address = raw["word_address"]
        target = raw["target"]
        instruction_source = word_address - 1
        opcode = image[instruction_source - image_base] if instruction_source >= image_base else None
        candidates: list[tuple[int, str, int, int]] = []
        for index, row in enumerate(region_xrefs):
            if row["target_address"] != target or index in used_xrefs:
                continue
            if row["source_address"] == instruction_source and opcode in supported_opcodes:
                candidates.append((index, "instruction", instruction_source, 3))
            elif row["source_address"] == word_address and "DATA" in row["type"].upper():
                candidates.append((index, "pointer", word_address, 2))
        if len(candidates) != 1:
            raise ExperimentError(
                f"raw moved-region word at {_hex(word_address)} -> {_hex(target)} has "
                f"{len(candidates)} matching Ghidra references"
            )
        xref_index, kind, source, width = candidates[0]
        used_xrefs.add(xref_index)
        row = region_xrefs[xref_index]
        block = next(
            block for block in blocks
            if block.original_start <= target < block.original_end
        )
        discoveries.append({
            "reference_id": f"ref-{source:04X}",
            "kind": kind,
            "source_original": source,
            "width": width,
            "operand_original": word_address,
            "opcode": opcode if kind == "instruction" else None,
            "opcode_name": supported_opcodes.get(opcode) if kind == "instruction" else None,
            "ghidra_type": row["type"],
            "source_function": row["source_function"],
            "target_original": target,
            "target_block": block.identifier,
            "target_is_interior": target != block.original_start,
        })
    if len(used_xrefs) != len(region_xrefs):
        missing = [
            f"{row['from']}->{row['to']}:{row['type']}"
            for index, row in enumerate(region_xrefs) if index not in used_xrefs
        ]
        raise ExperimentError(
            "Ghidra moved-region references were not independently matched: " + ", ".join(missing)
        )

    spans = sorted(
        (item["source_original"], item["source_original"] + item["width"])
        for item in discoveries
    )
    for prior, current in zip(spans, spans[1:]):
        if current[0] < prior[1]:
            raise ExperimentError(f"overlapping reference repairs at {_hex(current[0])}")

    summary = {
        "bounded_region": {"start": _hex(region_start), "end_exclusive": _hex(region_end)},
        "raw_big_endian_words": len(raw_words),
        "ghidra_references": len(region_xrefs),
        "matched_references": len(discoveries),
        "computed_references_into_region": len(computed),
        "instruction_references": sum(item["kind"] == "instruction" for item in discoveries),
        "pointer_references": sum(item["kind"] == "pointer" for item in discoveries),
        "interior_targets": sum(item["target_is_interior"] for item in discoveries),
        "calls": sum(item["ghidra_type"] == "UNCONDITIONAL_CALL" for item in discoveries),
        "jumps": sum(item["ghidra_type"] == "UNCONDITIONAL_JUMP" for item in discoveries),
        "ambiguous_references": 0,
        "target_counts": {
            _hex(block.original_start): sum(
                item["target_original"] == block.original_start for item in discoveries
            )
            for block in blocks
        },
    }
    return sorted(discoveries, key=lambda item: item["source_original"]), summary


def _check_expected_inventory(
    summary: dict[str, Any], expected: dict[str, Any], blocks: list[relocator.BlockMove]
) -> None:
    read = next(block for block in blocks if block.identifier == "sat-read")
    write = next(block for block in blocks if block.identifier == "sat-write")
    observed = {
        "total_references": summary["matched_references"],
        "sat_read_references": summary["target_counts"][_hex(read.original_start)],
        "sat_write_references": summary["target_counts"][_hex(write.original_start)],
        "unconditional_calls": summary["calls"],
        "unconditional_jumps": summary["jumps"],
        "interior_targets": summary["interior_targets"],
        "ambiguous_references": summary["ambiguous_references"],
    }
    if observed != expected:
        raise ExperimentError(f"reference inventory changed: expected {expected}, observed {observed}")


def _repair_references(
    reordered: bytes,
    original: bytes,
    image_base: int,
    blocks: list[relocator.BlockMove],
    discoveries: list[dict[str, Any]],
) -> tuple[bytes, list[dict[str, Any]]]:
    output = bytearray(reordered)
    log = []
    for item in discoveries:
        source = item["source_original"]
        destination_source = relocator.translate_reordered_address(source, blocks)
        target = item["target_original"]
        destination_target = relocator.translate_reordered_address(target, blocks)
        if item["kind"] == "instruction":
            original_bytes = original[source - image_base: source - image_base + 3]
            if original_bytes[0] != item["opcode"] or int.from_bytes(original_bytes[1:], "big") != target:
                raise ExperimentError(f"instruction evidence changed at {_hex(source)}")
            output_bytes = bytes([item["opcode"]]) + destination_target.to_bytes(2, "big")
        else:
            original_bytes = original[source - image_base: source - image_base + 2]
            if int.from_bytes(original_bytes, "big") != target:
                raise ExperimentError(f"pointer evidence changed at {_hex(source)}")
            output_bytes = destination_target.to_bytes(2, "big")
        offset = destination_source - image_base
        output[offset: offset + len(output_bytes)] = output_bytes
        log.append({
            "reference_id": item["reference_id"],
            "classification": "re-encoded",
            "kind": item["kind"],
            "ghidra_type": item["ghidra_type"],
            "source_function": item["source_function"],
            "source_original": _hex(source),
            "source_destination": _hex(destination_source),
            "target_original": _hex(target),
            "target_destination": _hex(destination_target),
            "target_block": item["target_block"],
            "target_is_interior": item["target_is_interior"],
            "original_hex": original_bytes.hex().upper(),
            "output_hex": output_bytes.hex().upper(),
            "status": "repaired",
        })
    return bytes(output), log


def _repair_member_checksums(
    original: bytes,
    output: bytes,
    image_base: int,
    semantic_spec: dict[str, Any],
    policy: dict[str, Any],
    occupied: list[dict[str, Any]],
) -> tuple[bytes, list[dict[str, Any]]]:
    if policy.get("algorithm") != "per_member_additive_8bit":
        raise ExperimentError("unsupported member integrity algorithm")
    expected_sum = rom_remapper.parse_int(policy["expected_sum"])
    correction_offset = rom_remapper.parse_int(policy["correction_offset"])
    if not 0 <= expected_sum <= 0xFF:
        raise ExperimentError("member integrity expected sum is not one byte")
    result = bytearray(output)
    repairs = []
    occupied_bytes = {
        address
        for item in occupied
        for address in range(item["source_original"], item["source_original"] + item["width"])
    }
    for member in semantic_spec["members"]:
        start = rom_remapper.parse_int(member["image_offset"])
        size = int(member["size"])
        source_member = original[start:start + size]
        output_member = bytes(result[start:start + size])
        if sum(source_member) & 0xFF != expected_sum:
            raise ExperimentError(f"original member checksum evidence failed for {member['socket']}")
        observed = sum(output_member) & 0xFF
        if observed == expected_sum:
            continue
        address = rom_remapper.parse_int(member["cpu_start"]) + correction_offset
        if address in occupied_bytes:
            raise ExperimentError(f"member checksum byte overlaps a reference repair at {_hex(address)}")
        if not (0 <= correction_offset < size):
            raise ExperimentError(f"member checksum offset is outside {member['socket']}")
        old_value = result[start + correction_offset]
        delta = (expected_sum - observed) & 0xFF
        new_value = (old_value + delta) & 0xFF
        result[start + correction_offset] = new_value
        if sum(result[start:start + size]) & 0xFF != expected_sum:
            raise ExperimentError(f"member checksum repair failed for {member['socket']}")
        repairs.append({
            "reference_id": f"checksum-{member['socket'].lower()}",
            "kind": "member_checksum",
            "source_original": address,
            "width": 1,
            "target_block": "rom-member-checksum",
            "classification": "re-encoded",
            "socket": member["socket"],
            "member": member["filename"],
            "checksum_before": f"0x{observed:02X}",
            "checksum_after": f"0x{expected_sum:02X}",
            "original_hex": f"{original[address - image_base]:02X}",
            "output_hex": f"{new_value:02X}",
            "source_destination": _hex(address),
            "evidence": policy["evidence"],
            "status": "repaired",
        })
    return bytes(result), repairs


def _mapping_records(
    original: bytes,
    image_base: int,
    blocks: list[relocator.BlockMove],
    discoveries: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    references_by_byte: dict[int, dict[str, Any]] = {}
    for item in discoveries:
        for address in range(item["source_original"], item["source_original"] + item["width"]):
            if address in references_by_byte:
                raise ExperimentError(f"ambiguous reference mapping at {_hex(address)}")
            references_by_byte[address] = item

    descriptors = []
    for offset in range(len(original)):
        address = image_base + offset
        destination = relocator.translate_reordered_address(address, blocks)
        ref = references_by_byte.get(address)
        block = next(
            (candidate for candidate in blocks
             if candidate.original_start <= address < candidate.original_end),
            None,
        )
        if ref:
            if ref["kind"] == "member_checksum":
                symbol = f"ROM_MEMBER_CHECKSUM_{ref['socket']}"
                rationale = "Additive ROM-member checksum byte re-encoded for the reset self-test."
            else:
                symbol = f"REFERENCE_{ref['source_original']:04X}_TO_{ref['target_block'].upper().replace('-', '_')}"
                rationale = "Reference operand re-encoded automatically for the relocated semantic target."
            descriptor = (
                destination, "re-encoded", f"reference:{ref['reference_id']}",
                symbol,
                "0019_sat_accessor_relocation",
                rationale,
            )
        elif block:
            descriptor = (
                destination, "relocated", f"block:{block.identifier}", block.semantic_symbol,
                block.feature_id, block.rationale,
            )
        else:
            descriptor = (
                destination, "unchanged", "original-preservation", "ORIGINAL_PRESERVED",
                "original_preservation", "Original byte preserved at its canonical address.",
            )
        descriptors.append((address, *descriptor))

    result = []
    start = 0
    while start < len(descriptors):
        end = start + 1
        while end < len(descriptors):
            prior = descriptors[end - 1]
            current = descriptors[end]
            if current[0] != prior[0] + 1 or current[1] != prior[1] + 1 or current[2:] != prior[2:]:
                break
            end += 1
        first = descriptors[start]
        last = descriptors[end - 1]
        result.append({
            "mapping_id": first[3] if first[3] != "original-preservation" else f"layout:{first[0]:04X}-{last[0] + 1:04X}",
            "semantic_symbol": first[4],
            "classification": first[2],
            "cardinality": "one_to_one",
            "original": {"start": _hex(first[0]), "end_exclusive": _hex(last[0] + 1)},
            "destination": {"start": _hex(first[1]), "end_exclusive": _hex(last[1] + 1)},
            "feature_id": first[5],
            "rationale": first[6],
        })
        start = end
    return result


def _audit(
    original: bytes,
    output: bytes,
    image_base: int,
    blocks: list[relocator.BlockMove],
    discoveries: list[dict[str, Any]],
) -> dict[str, Any]:
    repaired_bytes = {
        address
        for item in discoveries
        for address in range(item["source_original"], item["source_original"] + item["width"])
    }
    preserved = 0
    for offset, value in enumerate(original):
        source = image_base + offset
        destination = relocator.translate_reordered_address(source, blocks)
        if source not in repaired_bytes:
            if output[destination - image_base] != value:
                raise ExperimentError(
                    f"preserved byte mismatch {_hex(source)} -> {_hex(destination)}"
                )
            preserved += 1
    for block in blocks:
        start = block.destination_start - image_base
        if output[start:start + block.size] != block.original_bytes:
            raise ExperimentError(f"relocated block audit failed: {block.identifier}")
    changed = [
        image_base + offset for offset, (before, after) in enumerate(zip(original, output))
        if before != after
    ]
    return {
        "input_bytes": len(original),
        "output_bytes": len(output),
        "input_accounted_bytes": len(original),
        "output_accounted_bytes": len(output),
        "preserved_or_relocated_bytes_verified": preserved,
        "semantic_reencoded_bytes": len(repaired_bytes),
        "reference_instruction_or_pointer_bytes": sum(
            item["width"] for item in discoveries if item["kind"] != "member_checksum"
        ),
        "integrity_reencoded_bytes": sum(
            item["width"] for item in discoveries if item["kind"] == "member_checksum"
        ),
        "reference_repairs": len(discoveries),
        "changed_physical_bytes": len(changed),
        "unaccounted_output_differences": [],
        "first_changed_address": _hex(changed[0]) if changed else None,
        "last_changed_address": _hex(changed[-1]) if changed else None,
    }


def _difference_ranges(original: bytes, output: bytes, image_base: int) -> list[dict[str, Any]]:
    changed = [index for index, pair in enumerate(zip(original, output)) if pair[0] != pair[1]]
    if not changed:
        return []
    groups: list[tuple[int, int]] = []
    start = prior = changed[0]
    for offset in changed[1:]:
        if offset != prior + 1:
            groups.append((start, prior + 1))
            start = offset
        prior = offset
    groups.append((start, prior + 1))
    return [{
        "cpu_start": _hex(image_base + start),
        "cpu_end_exclusive": _hex(image_base + end),
        "size": end - start,
        "original_hex": original[start:end].hex().upper(),
        "output_hex": output[start:end].hex().upper(),
    } for start, end in groups]


def _member_at(spec: dict[str, Any], address: int) -> tuple[dict[str, Any], int]:
    for member in spec["members"]:
        start = rom_remapper.parse_int(member["cpu_start"])
        end = rom_remapper.parse_int(member["cpu_end_exclusive"])
        if start <= address < end:
            return member, address - start
    raise ExperimentError(f"address outside ROM members: {_hex(address)}")


def _provenance(
    semantic_spec: dict[str, Any], original: bytes, output: bytes, image_base: int,
    blocks: list[relocator.BlockMove], mappings: list[dict[str, Any]],
) -> bytes:
    by_destination: dict[int, int] = {}
    for offset in range(len(original)):
        source = image_base + offset
        destination = relocator.translate_reordered_address(source, blocks)
        if destination in by_destination:
            raise ExperimentError(f"ambiguous reverse mapping at {_hex(destination)}")
        by_destination[destination] = source
    lines = []
    for offset, value in enumerate(output):
        destination = image_base + offset
        source = by_destination[destination]
        mapping = next(
            item for item in mappings
            if rom_remapper.parse_int(item["destination"]["start"]) <= destination
            < rom_remapper.parse_int(item["destination"]["end_exclusive"])
        )
        destination_member, destination_offset = _member_at(semantic_spec, destination)
        source_member, source_offset = _member_at(semantic_spec, source)
        record = {
            "destination_cpu_address": _hex(destination),
            "destination_member": destination_member["filename"],
            "destination_member_offset": _hex(destination_offset),
            "output_byte": f"{value:02X}",
            "classification": mapping["classification"],
            "semantic_symbol": mapping["semantic_symbol"],
            "feature_id": mapping["feature_id"],
            "source_original_cpu_address": _hex(source),
            "source_original_member": source_member["filename"],
            "source_original_member_offset": _hex(source_offset),
            "source_original_byte": f"{original[source - image_base]:02X}",
        }
        lines.append(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
    return "".join(lines).encode("utf-8")


def _write_mame_archive(
    archive_path: Path, destination: Path, replacements: dict[str, bytes]
) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive_path) as source, zipfile.ZipFile(
        destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as output:
        for name in sorted(source.namelist()):
            data = replacements.get(name, source.read(name))
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            output.writestr(info, data)


def build(
    semantic_spec_path: Path, experiment_spec_path: Path, archive_path: Path,
    output_path: Path, source_commit: str,
) -> dict[str, Any]:
    semantic_spec = rom_remapper.read_json(semantic_spec_path)
    rom_remapper.validate_spec(semantic_spec)
    experiment_spec = rom_remapper.read_json(experiment_spec_path)
    original, archive_members, archive_hash = rom_remapper.load_archive(
        semantic_spec, archive_path
    )
    image_base = rom_remapper.parse_int(experiment_spec["input"]["cpu_start"])
    if _sha256(original) != experiment_spec["input"]["sha256"]:
        raise ExperimentError("experimental input image hash precondition failed")

    reordered = relocator.reorder_blocks(original, image_base, experiment_spec["blocks"])
    bounded_start = min(block.original_start for block in reordered.blocks)
    bounded_end = max(block.original_end for block in reordered.blocks)
    declared_region = experiment_spec["bounded_region"]
    if (
        rom_remapper.parse_int(declared_region["start"]) != bounded_start
        or rom_remapper.parse_int(declared_region["end_exclusive"]) != bounded_end
        or rom_remapper.parse_int(declared_region["following_fixed_address"]) != bounded_end
    ):
        raise ExperimentError("declared bounded region does not exactly match the block permutation")
    xref_path = ROOT / experiment_spec["reference_discovery"]["ghidra_xrefs"]
    xrefs = _load_xrefs(xref_path)
    supported = {
        rom_remapper.parse_int(key): value
        for key, value in experiment_spec["reference_discovery"]["supported_absolute_opcodes"].items()
    }
    discoveries, inventory = _discover_references(
        original, image_base, reordered.blocks, xrefs, supported
    )
    _check_expected_inventory(inventory, experiment_spec["expected_inventory"], reordered.blocks)
    output, repairs = _repair_references(
        reordered.output, original, image_base, reordered.blocks, discoveries
    )
    output, checksum_repairs = _repair_member_checksums(
        original, output, image_base, semantic_spec, experiment_spec["integrity_repair"],
        discoveries,
    )
    semantic_repairs = discoveries + checksum_repairs
    mappings = _mapping_records(original, image_base, reordered.blocks, semantic_repairs)
    audit = _audit(original, output, image_base, reordered.blocks, semantic_repairs)
    audit["reference_repairs"] = len(repairs)
    audit["integrity_repairs"] = len(checksum_repairs)

    build_metadata = {
        "experiment": experiment_spec["spec_id"],
        "profile": experiment_spec["profile"],
        "rom_revision": experiment_spec["input"]["rom_revision"],
        "cpu": experiment_spec["input"]["cpu"],
        "address_space": experiment_spec["input"]["address_space"],
        "source_commit": source_commit,
        "input_sha256": _sha256(original),
        "output_sha256": _sha256(output),
    }
    map_common = {
        "schema_version": "bpdx.experimental-address-map.v1",
        "build": build_metadata,
        "coverage": audit,
    }
    forward_map = {**map_common, "direction": "forward", "mappings": mappings}
    reverse_map = {
        **map_common,
        "direction": "reverse",
        "mappings": sorted(mappings, key=lambda item: rom_remapper.parse_int(item["destination"]["start"])),
    }
    differences = {
        "schema_version": "bpdx.semantic-difference-report.v1",
        "build": build_metadata,
        "summary": {
            "changed_bytes": audit["changed_physical_bytes"],
            "unaccounted_output_differences": [],
        },
        "ranges": _difference_ranges(original, output, image_base),
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".0019-stage-", dir=output_path.parent))
    try:
        rom_dir = stage / "roms"
        rom_dir.mkdir()
        stage.joinpath("video_8000.bin").write_bytes(output)
        _write_f9dasm_spot_check(
            stage / "video_8000.bin", stage / "relocated_sat_f9dasm.asm"
        )
        built_members: dict[str, bytes] = {}
        for member in semantic_spec["members"]:
            offset = rom_remapper.parse_int(member["image_offset"])
            data = output[offset:offset + int(member["size"])]
            built_members[member["filename"]] = data
            rom_dir.joinpath(member["filename"]).write_bytes(data)
        _write_mame_archive(archive_path, stage / "mame-roms/babypac.zip", built_members)
        stage.joinpath("forward_map.json").write_bytes(_json_bytes(forward_map))
        stage.joinpath("reverse_map.json").write_bytes(_json_bytes(reverse_map))
        stage.joinpath("reference_inventory.json").write_bytes(_json_bytes({
            "schema_version": "bpdx.reference-inventory.v1",
            "build": build_metadata,
            "summary": inventory,
            "references": [{
                **{key: value for key, value in item.items() if key not in {"source_original", "operand_original", "target_original", "opcode"}},
                "source_original": _hex(item["source_original"]),
                "operand_original": _hex(item["operand_original"]),
                "target_original": _hex(item["target_original"]),
                "opcode": f"0x{item['opcode']:02X}" if item["opcode"] is not None else None,
            } for item in discoveries],
        }))
        stage.joinpath("reference_repairs.json").write_bytes(_json_bytes({
            "schema_version": "bpdx.reference-repair-log.v1",
            "build": build_metadata,
            "repair_count": len(repairs),
            "repairs": repairs,
        }))
        stage.joinpath("integrity_repairs.json").write_bytes(_json_bytes({
            "schema_version": "bpdx.integrity-repair-log.v1",
            "build": build_metadata,
            "repair_count": len(checksum_repairs),
            "repairs": [{
                **{
                    key: value for key, value in item.items()
                    if key not in {"source_original", "width"}
                },
                "source_original": _hex(item["source_original"]),
            } for item in checksum_repairs],
        }))
        stage.joinpath("differences.json").write_bytes(_json_bytes(differences))
        stage.joinpath("byte_provenance.jsonl").write_bytes(
            _provenance(semantic_spec, original, output, image_base, reordered.blocks, mappings)
        )
        member_audit = []
        for member in semantic_spec["members"]:
            name = member["filename"]
            source = archive_members[name]
            built = built_members[name]
            member_audit.append({
                "socket": member["socket"], "filename": name,
                "input_sha256": _sha256(source), "output_sha256": _sha256(built),
                "byte_identical": source == built,
            })
        audit_document = {
            "schema_version": "bpdx.experimental-relocation-audit.v1",
            "build": build_metadata,
            "archive_sha256": archive_hash,
            "coverage": audit,
            "reference_inventory": inventory,
            "integrity_repairs": len(checksum_repairs),
            "members": member_audit,
            "blocks": [{
                "id": block.identifier,
                "original_start": _hex(block.original_start),
                "original_end_exclusive": _hex(block.original_end),
                "destination_start": _hex(block.destination_start),
                "destination_end_exclusive": _hex(block.destination_end),
                "bytes_preserved": True,
            } for block in reordered.blocks],
            "fixed_following_address": experiment_spec["bounded_region"]["following_fixed_address"],
            "fixed_following_byte_preserved": output[0xBC6F - image_base] == original[0xBC6F - image_base],
        }
        stage.joinpath("audit.json").write_bytes(_json_bytes(audit_document))
        audit_lines = [
            "Baby Pac-Man DX Prompt 0019 SAT accessor relocation audit",
            f"input SHA-256: {_sha256(original)}",
            f"output SHA-256: {_sha256(output)}",
            f"references discovered/repaired: {len(discoveries)}/{len(repairs)}",
            f"member checksum repairs: {len(checksum_repairs)}",
            f"raw words/Ghidra xrefs matched: {inventory['raw_big_endian_words']}/{inventory['ghidra_references']}",
            f"computed references into region: {inventory['computed_references_into_region']}",
            f"interior targets: {inventory['interior_targets']}",
            f"changed physical bytes: {audit['changed_physical_bytes']}",
            "unaccounted differences: 0",
            "input/output bytes accounted: 32768/32768",
            "BC6F preserved: yes",
        ]
        for item in member_audit:
            audit_lines.append(
                f"{item['socket']} {item['filename']}: byte-identical={'yes' if item['byte_identical'] else 'no'} "
                f"input={item['input_sha256']} output={item['output_sha256']}"
            )
        stage.joinpath("audit.txt").write_text("\n".join(audit_lines) + "\n", encoding="utf-8")
        artifact_hashes = {
            path.relative_to(stage).as_posix(): _sha256(path.read_bytes())
            for path in sorted(stage.rglob("*")) if path.is_file()
        }
        stage.joinpath("manifest.json").write_bytes(_json_bytes({
            "schema_version": "bpdx.experimental-build-manifest.v1",
            "build": build_metadata,
            "semantic_spec_sha256": _sha256(semantic_spec_path.read_bytes()),
            "experiment_spec_sha256": _sha256(experiment_spec_path.read_bytes()),
            "archive_sha256": archive_hash,
            "artifact_sha256": artifact_hashes,
        }))
        if output_path.exists():
            shutil.rmtree(output_path)
        os.replace(stage, output_path)
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise

    return {
        "output_directory": str(output_path),
        "input_sha256": _sha256(original),
        "output_sha256": _sha256(output),
        "reference_repairs": len(repairs),
        "integrity_repairs": len(checksum_repairs),
        "changed_physical_bytes": audit["changed_physical_bytes"],
        "members_changed": [item["socket"] for item in member_audit if not item["byte_identical"]],
        "mame_rompath": str(output_path / "mame-roms"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--semantic-spec", type=Path, default=DEFAULT_SEMANTIC_SPEC)
    parser.add_argument("--experiment-spec", type=Path, default=DEFAULT_EXPERIMENT_SPEC)
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--source-commit")
    args = parser.parse_args()
    try:
        result = build(
            args.semantic_spec.resolve(), args.experiment_spec.resolve(),
            args.archive.resolve(), args.output.resolve(), args.source_commit or _git_commit(),
        )
    except (ExperimentError, relocator.RelocationError, rom_remapper.SemanticBuildError) as exc:
        parser.exit(2, f"0019 relocation error: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
