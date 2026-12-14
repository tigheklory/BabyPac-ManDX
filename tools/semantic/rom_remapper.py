#!/usr/bin/env python3
"""Deterministic semantic builder and address lookup for Baby Pac-Man DX.

Only fixed-size, evidence-checked byte replacements are executable in v1.  The
generated map vocabulary can describe relocation and cardinality changes, but the
builder deliberately rejects them until MC6809 reference relocation is implemented.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Any, Iterable
import zipfile


SPEC_SCHEMA = "bpdx.semantic-spec.v1"
MAP_SCHEMA = "bpdx.generated-address-map.v1"
CLASSIFICATIONS = {
    "unchanged",
    "relocated",
    "re-encoded",
    "modified",
    "replaced",
    "removed",
    "added",
    "duplicated",
    "padding",
}
FIXED_REPLACEMENT_CLASSES = {"modified", "replaced", "re-encoded"}
DEFAULT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SPEC = DEFAULT_ROOT / "specs/semantic/vidiot_set1.json"


class SemanticBuildError(RuntimeError):
    """A fail-closed semantic build validation error."""


def parse_int(value: Any) -> int:
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value, 0)
        except ValueError as exc:
            raise SemanticBuildError(f"invalid integer value: {value!r}") from exc
    raise SemanticBuildError(f"invalid integer type: {type(value).__name__}")


def hex_addr(value: int) -> str:
    return f"0x{value:04X}" if value <= 0xFFFF else f"0x{value:X}"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_bytes(value: Any) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SemanticBuildError(f"cannot read JSON {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise SemanticBuildError(f"top-level JSON must be an object: {path}")
    return value


def _require_keys(value: dict[str, Any], keys: Iterable[str], context: str) -> None:
    missing = sorted(set(keys) - set(value))
    if missing:
        raise SemanticBuildError(f"{context} missing keys: {', '.join(missing)}")


def validate_spec(spec: dict[str, Any]) -> None:
    _require_keys(
        spec,
        ("schema_version", "spec_id", "identity", "members", "profiles", "classifications", "relocation"),
        "semantic spec",
    )
    if spec["schema_version"] != SPEC_SCHEMA:
        raise SemanticBuildError(f"unsupported semantic spec schema: {spec['schema_version']!r}")
    if set(spec["classifications"]) != CLASSIFICATIONS:
        raise SemanticBuildError("semantic spec must declare the complete v1 classification vocabulary")
    if spec["relocation"].get("implemented") is not False:
        raise SemanticBuildError("v1 must not claim variable-length relocation is implemented")

    identity = spec["identity"]
    _require_keys(
        identity,
        ("rom_revision", "cpu", "address_space", "cpu_start", "cpu_end_exclusive", "archive", "combined_image"),
        "identity",
    )
    image_start = parse_int(identity["cpu_start"])
    image_end = parse_int(identity["cpu_end_exclusive"])
    image_size = image_end - image_start
    if image_size <= 0 or image_size != int(identity["combined_image"]["size"]):
        raise SemanticBuildError("identity CPU range and combined image size disagree")

    members = spec["members"]
    if not isinstance(members, list) or not members:
        raise SemanticBuildError("members must be a non-empty list")
    cpu_cursor = image_start
    file_cursor = 0
    names: set[str] = set()
    sockets: set[str] = set()
    for index, member in enumerate(members):
        _require_keys(
            member,
            ("socket", "filename", "cpu_start", "cpu_end_exclusive", "image_offset", "size", "sha256", "semantic_symbol"),
            f"member {index}",
        )
        start = parse_int(member["cpu_start"])
        end = parse_int(member["cpu_end_exclusive"])
        offset = parse_int(member["image_offset"])
        size = int(member["size"])
        if start != cpu_cursor or offset != file_cursor:
            raise SemanticBuildError(f"member {member['socket']} is not contiguous in CPU and file order")
        if end - start != size:
            raise SemanticBuildError(f"member {member['socket']} range does not equal declared size")
        if member["filename"] in names or member["socket"] in sockets:
            raise SemanticBuildError("member filenames and sockets must be unique")
        names.add(member["filename"])
        sockets.add(member["socket"])
        cpu_cursor = end
        file_cursor += size
    if cpu_cursor != image_end or file_cursor != image_size:
        raise SemanticBuildError("members do not account for the complete canonical image")

    profiles = spec["profiles"]
    for required in ("stock", "classic_plus", "dx"):
        if required not in profiles:
            raise SemanticBuildError(f"required build profile is missing: {required}")
    if profiles["stock"].get("inherits") is not None:
        raise SemanticBuildError("stock must not inherit another profile")
    if profiles["classic_plus"].get("inherits") != "stock":
        raise SemanticBuildError("classic_plus must inherit stock")
    if profiles["dx"].get("inherits") != "classic_plus":
        raise SemanticBuildError("dx must inherit classic_plus")
    for name in profiles:
        resolve_profile(spec, name)


def resolve_profile(spec: dict[str, Any], profile: str) -> dict[str, Any]:
    profiles = spec.get("profiles", {})
    if profile not in profiles:
        raise SemanticBuildError(f"unknown profile: {profile}")
    visiting: set[str] = set()
    ancestry: list[str] = []
    replacements: list[dict[str, Any]] = []
    features: list[str] = []
    planned_features: list[str] = []

    def visit(name: str) -> None:
        if name in visiting:
            raise SemanticBuildError(f"profile inheritance cycle at {name}")
        if name in ancestry:
            return
        visiting.add(name)
        data = profiles.get(name)
        if not isinstance(data, dict):
            raise SemanticBuildError(f"profile is not an object: {name}")
        parent = data.get("inherits")
        if parent is not None:
            if parent not in profiles:
                raise SemanticBuildError(f"profile {name} inherits unknown profile {parent}")
            visit(parent)
        visiting.remove(name)
        ancestry.append(name)
        features.extend(data.get("features", []))
        planned_features.extend(data.get("planned_features", []))
        replacements.extend(data.get("replacements", []))

    visit(profile)
    ids = [str(item.get("id")) for item in replacements]
    if len(ids) != len(set(ids)):
        raise SemanticBuildError(f"duplicate replacement id in resolved profile {profile}")
    return {
        "name": profile,
        "ancestry": ancestry,
        "features": list(dict.fromkeys(features)),
        "planned_features": list(dict.fromkeys(planned_features)),
        "replacements": replacements,
    }


def load_archive(spec: dict[str, Any], archive_path: Path) -> tuple[bytes, dict[str, bytes], str]:
    try:
        archive_data = archive_path.read_bytes()
    except OSError as exc:
        raise SemanticBuildError(f"cannot read ROM archive {archive_path}: {exc}") from exc
    archive_hash = sha256_bytes(archive_data)
    expected_archive = spec["identity"]["archive"]["sha256"]
    if archive_hash != expected_archive:
        raise SemanticBuildError(
            f"incompatible ROM archive SHA-256: expected {expected_archive}, got {archive_hash}"
        )

    member_data: dict[str, bytes] = {}
    try:
        with zipfile.ZipFile(archive_path) as rom_zip:
            for member in spec["members"]:
                name = member["filename"]
                data = rom_zip.read(name)
                if len(data) != int(member["size"]):
                    raise SemanticBuildError(f"wrong size for {name}: {len(data)}")
                actual = sha256_bytes(data)
                if actual != member["sha256"]:
                    raise SemanticBuildError(f"member SHA-256 mismatch for {name}: {actual}")
                member_data[name] = data
    except (OSError, KeyError, zipfile.BadZipFile) as exc:
        raise SemanticBuildError(f"cannot verify ROM archive {archive_path}: {exc}") from exc

    combined = b"".join(member_data[item["filename"]] for item in spec["members"])
    expected_combined = spec["identity"]["combined_image"]
    if len(combined) != int(expected_combined["size"]):
        raise SemanticBuildError("combined input image has the wrong size")
    actual_combined = sha256_bytes(combined)
    if actual_combined != expected_combined["sha256"]:
        raise SemanticBuildError(
            f"combined input image SHA-256 mismatch: expected {expected_combined['sha256']}, got {actual_combined}"
        )
    return combined, member_data, archive_hash


def _cpu_range(item: dict[str, Any], spec: dict[str, Any], context: str) -> tuple[int, int]:
    _require_keys(item, ("cpu", "address_space", "start", "end_exclusive"), context)
    identity = spec["identity"]
    if item["cpu"] != identity["cpu"] or item["address_space"] != identity["address_space"]:
        raise SemanticBuildError(f"{context} uses a non-canonical CPU/address space")
    start = parse_int(item["start"])
    end = parse_int(item["end_exclusive"])
    if end <= start:
        raise SemanticBuildError(f"{context} must have positive length")
    return start, end


def _replacement_bytes(source: dict[str, Any], spec_path: Path, length: int) -> tuple[bytes, dict[str, Any]]:
    kind = source.get("kind")
    if kind == "inline_hex":
        try:
            data = bytes.fromhex(source["hex"])
        except (KeyError, ValueError) as exc:
            raise SemanticBuildError("invalid inline replacement hex") from exc
        provenance = {"kind": "inline_hex", "location": f"{spec_path.name}#replacement.source.hex"}
    elif kind == "file":
        _require_keys(source, ("path", "sha256"), "replacement file source")
        source_path = (spec_path.parent / source["path"]).resolve()
        try:
            full_data = source_path.read_bytes()
        except OSError as exc:
            raise SemanticBuildError(f"cannot read replacement source {source_path}: {exc}") from exc
        actual_hash = sha256_bytes(full_data)
        if actual_hash != source["sha256"]:
            raise SemanticBuildError(f"replacement source SHA-256 mismatch for {source_path}")
        offset = int(source.get("offset", 0))
        source_length = int(source.get("length", length))
        if offset < 0 or source_length <= 0 or offset + source_length > len(full_data):
            raise SemanticBuildError(f"replacement source slice is out of range: {source_path}")
        data = full_data[offset : offset + source_length]
        provenance = {
            "kind": "file",
            "path": source["path"],
            "file_sha256": actual_hash,
            "offset": offset,
            "length": source_length,
        }
    else:
        raise SemanticBuildError(f"unsupported replacement source kind: {kind!r}")
    if len(data) != length:
        raise SemanticBuildError(f"replacement length {len(data)} does not match fixed range length {length}")
    return data, provenance


def apply_replacements(
    spec: dict[str, Any],
    spec_path: Path,
    original: bytes,
    replacements: list[dict[str, Any]],
) -> tuple[bytes, list[dict[str, Any]]]:
    image_start = parse_int(spec["identity"]["cpu_start"])
    image_end = parse_int(spec["identity"]["cpu_end_exclusive"])
    output = bytearray(original)
    resolved: list[dict[str, Any]] = []
    occupied: list[tuple[int, int, str]] = []

    for index, replacement in enumerate(replacements):
        _require_keys(
            replacement,
            ("id", "semantic_symbol", "classification", "feature_id", "rationale", "original", "destination", "expected_hex", "source"),
            f"replacement {index}",
        )
        classification = replacement["classification"]
        if classification not in FIXED_REPLACEMENT_CLASSES:
            raise SemanticBuildError(
                f"replacement {replacement['id']} requests unsupported executable classification {classification!r}"
            )
        original_start, original_end = _cpu_range(replacement["original"], spec, "replacement original")
        dest_start, dest_end = _cpu_range(replacement["destination"], spec, "replacement destination")
        if original_start < image_start or original_end > image_end:
            raise SemanticBuildError(f"replacement {replacement['id']} original range is outside the Vidiot ROM range")
        if dest_start < image_start or dest_end > image_end:
            raise SemanticBuildError(f"replacement {replacement['id']} destination is outside the Vidiot ROM range")
        if original_start != dest_start or original_end != dest_end:
            raise SemanticBuildError(
                f"replacement {replacement['id']} requires unresolved relocation; v1 accepts fixed in-place ranges only"
            )
        containing = [
            m for m in spec["members"]
            if parse_int(m["cpu_start"]) <= original_start and original_end <= parse_int(m["cpu_end_exclusive"])
        ]
        if len(containing) != 1:
            raise SemanticBuildError(f"replacement {replacement['id']} crosses a ROM member boundary")
        for used_start, used_end, used_id in occupied:
            if max(dest_start, used_start) < min(dest_end, used_end):
                raise SemanticBuildError(f"replacement {replacement['id']} overlaps replacement {used_id}")
        occupied.append((dest_start, dest_end, replacement["id"]))

        try:
            expected = bytes.fromhex(replacement["expected_hex"])
        except ValueError as exc:
            raise SemanticBuildError(f"replacement {replacement['id']} has invalid expected_hex") from exc
        length = original_end - original_start
        if len(expected) != length:
            raise SemanticBuildError(f"replacement {replacement['id']} expected-byte length mismatch")
        offset = original_start - image_start
        observed = original[offset : offset + length]
        if observed != expected:
            raise SemanticBuildError(
                f"replacement {replacement['id']} original-byte precondition failed at {hex_addr(original_start)}"
            )
        new_data, source_provenance = _replacement_bytes(replacement["source"], spec_path, length)
        source_provenance["semantic_location"] = (
            f"{spec['spec_id']}#replacement/{replacement['id']}"
        )
        output[offset : offset + length] = new_data
        resolved.append(
            {
                **replacement,
                "original_start": original_start,
                "original_end_exclusive": original_end,
                "destination_start": dest_start,
                "destination_end_exclusive": dest_end,
                "expected_sha256": sha256_bytes(expected),
                "replacement_sha256": sha256_bytes(new_data),
                "replacement_bytes": new_data,
                "source_provenance": source_provenance,
            }
        )
    return bytes(output), sorted(resolved, key=lambda item: item["destination_start"])


def _endpoint(spec: dict[str, Any], start: int, end: int) -> dict[str, Any]:
    return {
        "cpu": spec["identity"]["cpu"],
        "address_space": spec["identity"]["address_space"],
        "start": hex_addr(start),
        "end_exclusive": hex_addr(end),
    }


def create_mappings(spec: dict[str, Any], profile: str, resolved: list[dict[str, Any]]) -> list[dict[str, Any]]:
    mappings: list[dict[str, Any]] = []
    for member in spec["members"]:
        member_start = parse_int(member["cpu_start"])
        member_end = parse_int(member["cpu_end_exclusive"])
        cuts = {member_start, member_end}
        for replacement in resolved:
            start = replacement["destination_start"]
            end = replacement["destination_end_exclusive"]
            if member_start <= start and end <= member_end:
                cuts.update((start, end))
        boundaries = sorted(cuts)
        for start, end in zip(boundaries, boundaries[1:]):
            replacement = next(
                (item for item in resolved if item["destination_start"] <= start and end <= item["destination_end_exclusive"]),
                None,
            )
            image_offset = parse_int(member["image_offset"]) + start - member_start
            base: dict[str, Any] = {
                "mapping_id": f"{profile}:{member['socket']}:{start:04X}-{end:04X}",
                "semantic_symbol": replacement["semantic_symbol"] if replacement else member["semantic_symbol"],
                "classification": replacement["classification"] if replacement else "unchanged",
                "cardinality": "one_to_one",
                "original": _endpoint(spec, start, end),
                "destination": _endpoint(spec, start, end),
                "original_file": {
                    "artifact": member["filename"],
                    "socket": member["socket"],
                    "offset_start": hex_addr(image_offset - parse_int(member["image_offset"])),
                    "offset_end_exclusive": hex_addr(image_offset - parse_int(member["image_offset"]) + end - start),
                    "combined_image_offset_start": hex_addr(image_offset),
                },
                "destination_file": {
                    "artifact": member["filename"],
                    "socket": member["socket"],
                    "offset_start": hex_addr(image_offset - parse_int(member["image_offset"])),
                    "offset_end_exclusive": hex_addr(image_offset - parse_int(member["image_offset"]) + end - start),
                    "combined_image_offset_start": hex_addr(image_offset),
                },
                "feature_id": replacement["feature_id"] if replacement else "stock_baseline",
                "rationale": replacement["rationale"] if replacement else "Preserve unknown and known original bytes at their immutable set-1 CPU addresses.",
            }
            if replacement:
                offset = start - replacement["original_start"]
                length = end - start
                expected = bytes.fromhex(replacement["expected_hex"])[offset : offset + length]
                base["original_byte_precondition"] = {
                    "expected_hex": expected.hex(),
                    "sha256": sha256_bytes(expected),
                }
                base["replacement_source"] = replacement["source_provenance"]
            mappings.append(base)
    return mappings


def _range_coverage(
    mappings: list[dict[str, Any]], endpoint_name: str, expected_start: int, expected_end: int
) -> tuple[int, list[dict[str, str]], list[dict[str, str]]]:
    intervals: list[tuple[int, int, str]] = []
    for mapping in mappings:
        endpoint = mapping.get(endpoint_name)
        if endpoint is None:
            continue
        intervals.append((parse_int(endpoint["start"]), parse_int(endpoint["end_exclusive"]), mapping["mapping_id"]))
    intervals.sort()
    cursor = expected_start
    accounted = 0
    gaps: list[dict[str, str]] = []
    overlaps: list[dict[str, str]] = []
    for start, end, mapping_id in intervals:
        if start > cursor:
            gaps.append({"start": hex_addr(cursor), "end_exclusive": hex_addr(start)})
        if start < cursor:
            overlaps.append({"mapping_id": mapping_id, "start": hex_addr(start), "prior_end": hex_addr(cursor)})
        cursor = max(cursor, end)
        accounted += end - start
    if cursor < expected_end:
        gaps.append({"start": hex_addr(cursor), "end_exclusive": hex_addr(expected_end)})
    if intervals and intervals[-1][1] > expected_end:
        overlaps.append({"mapping_id": intervals[-1][2], "start": hex_addr(expected_end), "prior_end": hex_addr(intervals[-1][1])})
    return accounted, gaps, overlaps


def audit_images(
    spec: dict[str, Any],
    original: bytes,
    output: bytes,
    mappings: list[dict[str, Any]],
    resolved: list[dict[str, Any]],
) -> dict[str, Any]:
    if len(original) != len(output):
        raise SemanticBuildError("v1 output length differs from input; unresolved relocation was not accepted")
    image_start = parse_int(spec["identity"]["cpu_start"])
    image_end = parse_int(spec["identity"]["cpu_end_exclusive"])
    input_accounted, input_gaps, input_overlaps = _range_coverage(mappings, "original", image_start, image_end)
    output_accounted, output_gaps, output_overlaps = _range_coverage(mappings, "destination", image_start, image_end)
    if input_gaps or input_overlaps or input_accounted != len(original):
        raise SemanticBuildError(f"input byte accounting failed: gaps={input_gaps}, overlaps={input_overlaps}")
    if output_gaps or output_overlaps or output_accounted != len(output):
        raise SemanticBuildError(f"output byte accounting failed: gaps={output_gaps}, overlaps={output_overlaps}")

    allowed_changed_offsets: set[int] = set()
    for replacement in resolved:
        allowed_changed_offsets.update(
            range(replacement["destination_start"] - image_start, replacement["destination_end_exclusive"] - image_start)
        )
    changed_offsets = [index for index, (before, after) in enumerate(zip(original, output)) if before != after]
    unaccounted = [index for index in changed_offsets if index not in allowed_changed_offsets]
    if unaccounted:
        raise SemanticBuildError(
            f"unaccounted output difference at CPU address {hex_addr(image_start + unaccounted[0])}"
        )
    for mapping in mappings:
        if mapping["classification"] == "unchanged":
            start = parse_int(mapping["destination"]["start"]) - image_start
            end = parse_int(mapping["destination"]["end_exclusive"]) - image_start
            if original[start:end] != output[start:end]:
                raise SemanticBuildError(f"unchanged mapping differs: {mapping['mapping_id']}")

    classification_counts = {name: 0 for name in sorted(CLASSIFICATIONS)}
    for mapping in mappings:
        classification_counts[mapping["classification"]] += (
            parse_int(mapping["destination"]["end_exclusive"]) - parse_int(mapping["destination"]["start"])
        )
    return {
        "input_bytes": len(original),
        "input_accounted_bytes": input_accounted,
        "output_bytes": len(output),
        "output_accounted_bytes": output_accounted,
        "changed_bytes": len(changed_offsets),
        "unchanged_bytes": len(output) - len(changed_offsets),
        "declared_replacement_ranges": len(resolved),
        "unaccounted_output_differences": [],
        "gaps": [],
        "overlaps": [],
        "classification_bytes": classification_counts,
    }


def _difference_ranges(
    spec: dict[str, Any], original: bytes, output: bytes, mappings: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    image_start = parse_int(spec["identity"]["cpu_start"])
    changed = [i for i, pair in enumerate(zip(original, output)) if pair[0] != pair[1]]
    if not changed:
        return []
    groups: list[tuple[int, int]] = []
    start = prior = changed[0]
    for value in changed[1:]:
        if value != prior + 1:
            groups.append((start, prior + 1))
            start = value
        prior = value
    groups.append((start, prior + 1))
    result = []
    for start, end in groups:
        cpu_start = image_start + start
        mapping = next(
            item for item in mappings
            if parse_int(item["destination"]["start"]) <= cpu_start < parse_int(item["destination"]["end_exclusive"])
        )
        result.append(
            {
                "cpu_start": hex_addr(cpu_start),
                "cpu_end_exclusive": hex_addr(image_start + end),
                "size": end - start,
                "classification": mapping["classification"],
                "semantic_symbol": mapping["semantic_symbol"],
                "original_hex": original[start:end].hex(),
                "output_hex": output[start:end].hex(),
            }
        )
    return result


def _member_for_offset(spec: dict[str, Any], offset: int) -> tuple[dict[str, Any], int]:
    for member in spec["members"]:
        member_offset = parse_int(member["image_offset"])
        if member_offset <= offset < member_offset + int(member["size"]):
            return member, offset - member_offset
    raise SemanticBuildError(f"combined image offset is outside member ranges: {offset}")


def _provenance_lines(
    spec: dict[str, Any], original: bytes, output: bytes, mappings: list[dict[str, Any]]
) -> bytes:
    image_start = parse_int(spec["identity"]["cpu_start"])
    records: list[bytes] = []
    for offset, output_byte in enumerate(output):
        address = image_start + offset
        mapping = next(
            item for item in mappings
            if parse_int(item["destination"]["start"]) <= address < parse_int(item["destination"]["end_exclusive"])
        )
        member, member_offset = _member_for_offset(spec, offset)
        record: dict[str, Any] = {
            "output_combined_offset": hex_addr(offset),
            "destination_cpu_address": hex_addr(address),
            "destination_cpu": spec["identity"]["cpu"],
            "destination_address_space": spec["identity"]["address_space"],
            "destination_member": member["filename"],
            "destination_socket": member["socket"],
            "destination_member_offset": hex_addr(member_offset),
            "output_byte": f"{output_byte:02x}",
            "classification": mapping["classification"],
            "semantic_symbol": mapping["semantic_symbol"],
            "feature_id": mapping["feature_id"],
            "sources": [
                {
                    "original_cpu_address": hex_addr(address),
                    "original_combined_offset": hex_addr(offset),
                    "original_member": member["filename"],
                    "original_member_offset": hex_addr(member_offset),
                    "original_byte": f"{original[offset]:02x}",
                }
            ],
        }
        if "replacement_source" in mapping:
            record["replacement_source"] = mapping["replacement_source"]
        records.append(json.dumps(record, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n")
    return b"".join(records)


def _source_commit(explicit: str | None) -> str:
    if explicit:
        return explicit
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=DEFAULT_ROOT, text=True, capture_output=True, check=False
    )
    if result.returncode != 0:
        raise SemanticBuildError("cannot determine source commit; pass --source-commit explicitly")
    return result.stdout.strip()


def _build_metadata(
    spec: dict[str, Any], profile: str, source_commit: str, original: bytes, output: bytes
) -> dict[str, Any]:
    return {
        "spec_id": spec["spec_id"],
        "rom_revision": spec["identity"]["rom_revision"],
        "profile": profile,
        "source_commit": source_commit,
        "input_sha256": sha256_bytes(original),
        "output_sha256": sha256_bytes(output),
        "cpu": spec["identity"]["cpu"],
        "address_space": spec["identity"]["address_space"],
    }


def _artifact_hashes(root: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for path in sorted(item for item in root.rglob("*") if item.is_file() and item.name != "manifest.json"):
        result[path.relative_to(root).as_posix()] = sha256_bytes(path.read_bytes())
    return result


def build_profile(
    spec_path: Path,
    archive_path: Path,
    output_root: Path,
    profile: str,
    source_commit: str,
) -> dict[str, Any]:
    spec = read_json(spec_path)
    validate_spec(spec)
    resolved_profile = resolve_profile(spec, profile)
    original, member_data, archive_hash = load_archive(spec, archive_path)
    output, resolved_replacements = apply_replacements(
        spec, spec_path, original, resolved_profile["replacements"]
    )
    mappings = create_mappings(spec, profile, resolved_replacements)
    coverage = audit_images(spec, original, output, mappings, resolved_replacements)
    build = _build_metadata(spec, profile, source_commit, original, output)
    build["spec_sha256"] = sha256_bytes(spec_path.read_bytes())
    forward_map = {
        "$schema": "../../../specs/semantic/schema/generated_address_map_v1.schema.json",
        "schema_version": MAP_SCHEMA,
        "direction": "forward",
        "build": build,
        "mappings": mappings,
        "coverage": coverage,
    }
    reverse_map = {
        "$schema": "../../../specs/semantic/schema/generated_address_map_v1.schema.json",
        "schema_version": MAP_SCHEMA,
        "direction": "reverse",
        "build": build,
        "mappings": sorted(
            mappings,
            key=lambda item: (
                parse_int(item["destination"]["start"]) if item["destination"] else 1 << 32,
                item["mapping_id"],
            ),
        ),
        "coverage": coverage,
    }
    differences = {
        "schema_version": "bpdx.semantic-difference-report.v1",
        "build": build,
        "summary": {
            "changed_bytes": coverage["changed_bytes"],
            "unaccounted_output_differences": coverage["unaccounted_output_differences"],
        },
        "ranges": _difference_ranges(spec, original, output, mappings),
    }

    output_root.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=f".{profile}.stage-", dir=output_root))
    try:
        rom_dir = stage / "roms"
        rom_dir.mkdir()
        stage.joinpath("video_8000.bin").write_bytes(output)
        for member in spec["members"]:
            start = parse_int(member["image_offset"])
            end = start + int(member["size"])
            rom_dir.joinpath(member["filename"]).write_bytes(output[start:end])
        stage.joinpath("forward_map.json").write_bytes(json_bytes(forward_map))
        stage.joinpath("reverse_map.json").write_bytes(json_bytes(reverse_map))
        stage.joinpath("differences.json").write_bytes(json_bytes(differences))
        stage.joinpath("byte_provenance.jsonl").write_bytes(
            _provenance_lines(spec, original, output, mappings)
        )
        audit_lines = [
            f"Baby Pac-Man DX semantic ROM audit: {profile}",
            f"spec: {spec['spec_id']} ({spec['schema_version']})",
            f"source commit: {source_commit}",
            f"archive SHA-256: {archive_hash}",
            f"input image SHA-256: {sha256_bytes(original)}",
            f"output image SHA-256: {sha256_bytes(output)}",
            f"input bytes accounted: {coverage['input_accounted_bytes']}/{coverage['input_bytes']}",
            f"output bytes accounted: {coverage['output_accounted_bytes']}/{coverage['output_bytes']}",
            f"changed bytes: {coverage['changed_bytes']}",
            f"unaccounted differences: {len(coverage['unaccounted_output_differences'])}",
            "gaps: 0",
            "overlaps: 0",
        ]
        for member in spec["members"]:
            source_hash = sha256_bytes(member_data[member["filename"]])
            built_hash = sha256_bytes((rom_dir / member["filename"]).read_bytes())
            audit_lines.append(
                f"{member['socket']} {member['filename']}: input={source_hash} output={built_hash} "
                f"byte_identical={'yes' if source_hash == built_hash else 'no'}"
            )
        stage.joinpath("audit.txt").write_text("\n".join(audit_lines) + "\n", encoding="utf-8")
        manifest = {
            "schema_version": "bpdx.semantic-build-manifest.v1",
            "spec_id": spec["spec_id"],
            "spec_sha256": sha256_bytes(spec_path.read_bytes()),
            "profile": profile,
            "profile_ancestry": resolved_profile["ancestry"],
            "features": resolved_profile["features"],
            "planned_features": resolved_profile["planned_features"],
            "source_commit": source_commit,
            "archive_sha256": archive_hash,
            "input_image_sha256": sha256_bytes(original),
            "output_image_sha256": sha256_bytes(output),
            "replacement_count": len(resolved_replacements),
            "coverage": coverage,
            "artifact_sha256": _artifact_hashes(stage),
        }
        stage.joinpath("manifest.json").write_bytes(json_bytes(manifest))
        destination = output_root / profile
        if destination.exists():
            shutil.rmtree(destination)
        os.replace(stage, destination)
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    return {
        "profile": profile,
        "output_dir": str((output_root / profile).resolve()),
        "input_sha256": sha256_bytes(original),
        "output_sha256": sha256_bytes(output),
        "changed_bytes": coverage["changed_bytes"],
        "replacement_count": len(resolved_replacements),
        "byte_identical": original == output,
    }


def _tree_bytes(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(item for item in root.rglob("*") if item.is_file())
    }


def validate_all(
    spec_path: Path, archive_path: Path, output_root: Path, source_commit: str
) -> dict[str, Any]:
    archive_hash_before = sha256_bytes(archive_path.read_bytes())
    first_results = [
        build_profile(spec_path, archive_path, output_root, name, source_commit)
        for name in ("stock", "classic_plus", "dx")
    ]
    with tempfile.TemporaryDirectory(prefix="bpdx-semantic-repeat-") as temp_name:
        repeat_root = Path(temp_name)
        repeat_results = [
            build_profile(spec_path, archive_path, repeat_root, name, source_commit)
            for name in ("stock", "classic_plus", "dx")
        ]
        for profile in ("stock", "classic_plus", "dx"):
            first_tree = _tree_bytes(output_root / profile)
            repeat_tree = _tree_bytes(repeat_root / profile)
            if first_tree != repeat_tree:
                raise SemanticBuildError(f"non-deterministic artifacts for profile {profile}")
    archive_hash_after = sha256_bytes(archive_path.read_bytes())
    if archive_hash_before != archive_hash_after:
        raise SemanticBuildError("original ROM archive changed during validation")
    if not all(result["byte_identical"] for result in first_results):
        raise SemanticBuildError("one or more empty production profiles was not byte-identical")
    summary = {
        "schema_version": "bpdx.semantic-validation.v1",
        "source_commit": source_commit,
        "archive_sha256_before": archive_hash_before,
        "archive_sha256_after": archive_hash_after,
        "archive_unchanged": True,
        "deterministic_artifacts": True,
        "profiles": first_results,
        "repeat_profiles": [
            {key: value for key, value in result.items() if key != "output_dir"}
            for result in repeat_results
        ],
        "all_profiles_byte_identical": True,
        "member_count_per_profile": 4,
        "bytes_accounted_per_profile": 32768,
    }
    output_root.mkdir(parents=True, exist_ok=True)
    output_root.joinpath("validation_summary.json").write_bytes(json_bytes(summary))
    return summary


def lookup_address(map_data: dict[str, Any], direction: str, address: int) -> dict[str, Any]:
    endpoint_name = "original" if direction == "forward" else "destination"
    mapped_name = "destination" if direction == "forward" else "original"
    hits: list[dict[str, Any]] = []
    for mapping in map_data.get("mappings", []):
        endpoint = mapping.get(endpoint_name)
        if endpoint is None:
            continue
        start = parse_int(endpoint["start"])
        end = parse_int(endpoint["end_exclusive"])
        if not (start <= address < end):
            continue
        mapped = mapping.get(mapped_name)
        hit = {
            "mapping_id": mapping["mapping_id"],
            "semantic_symbol": mapping["semantic_symbol"],
            "classification": mapping["classification"],
            "cardinality": mapping["cardinality"],
            "query_offset_in_range": address - start,
            "rationale": mapping.get("rationale", ""),
        }
        if mapped is None:
            hit["mapped_address"] = None
            hit["status"] = "removed" if direction == "forward" else "added"
        else:
            mapped_start = parse_int(mapped["start"])
            mapped_end = parse_int(mapped["end_exclusive"])
            if end - start != mapped_end - mapped_start:
                hit["mapped_address"] = None
                hit["mapped_range"] = mapped
                hit["status"] = "range_mapping_requires_relocation_resolution"
            else:
                hit["mapped_address"] = hex_addr(mapped_start + address - start)
                hit["status"] = "mapped"
        hits.append(hit)
    return {
        "schema_version": "bpdx.semantic-lookup-result.v1",
        "direction": direction,
        "query_address": hex_addr(address),
        "hit_count": len(hits),
        "ambiguous": len(hits) > 1,
        "hits": hits,
    }


def _map_path(path: Path, direction: str) -> Path:
    return path / f"{direction}_map.json" if path.is_dir() else path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    build_parser = subparsers.add_parser("build", help="build one semantic ROM profile")
    build_parser.add_argument("--profile", required=True, choices=("stock", "classic_plus", "dx"))
    build_parser.add_argument("--spec", type=Path, default=DEFAULT_SPEC)
    build_parser.add_argument("--archive", type=Path, default=DEFAULT_ROOT / "roms/babypac.zip")
    build_parser.add_argument("--output-root", type=Path, default=DEFAULT_ROOT / "artifacts/semantic")
    build_parser.add_argument("--source-commit")

    validate_parser = subparsers.add_parser("validate", help="build and deterministically verify all profiles")
    validate_parser.add_argument("--spec", type=Path, default=DEFAULT_SPEC)
    validate_parser.add_argument("--archive", type=Path, default=DEFAULT_ROOT / "roms/babypac.zip")
    validate_parser.add_argument("--output-root", type=Path, default=DEFAULT_ROOT / "artifacts/semantic")
    validate_parser.add_argument("--source-commit")

    lookup_parser = subparsers.add_parser("lookup", help="look up an address in either direction")
    lookup_parser.add_argument("--map", type=Path, required=True)
    lookup_parser.add_argument("--direction", choices=("forward", "reverse"), required=True)
    lookup_parser.add_argument("--address", required=True)

    args = parser.parse_args()
    try:
        if args.command == "build":
            result = build_profile(
                args.spec.resolve(),
                args.archive.resolve(),
                args.output_root.resolve(),
                args.profile,
                _source_commit(args.source_commit),
            )
            print(json.dumps(result, indent=2, sort_keys=True))
        elif args.command == "validate":
            result = validate_all(
                args.spec.resolve(),
                args.archive.resolve(),
                args.output_root.resolve(),
                _source_commit(args.source_commit),
            )
            print(json.dumps(result, indent=2, sort_keys=True))
        else:
            map_path = _map_path(args.map, args.direction)
            map_data = read_json(map_path)
            result = lookup_address(map_data, args.direction, parse_int(args.address))
            print(json.dumps(result, indent=2, sort_keys=True))
    except SemanticBuildError as exc:
        parser.exit(2, f"semantic ROM error: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
