#!/usr/bin/env python3
"""Evidence-driven variable-length MC6809 ROM relocation.

Processor-independent shift/layout routines are adapted directly from Rastan's
``tools/translation/shift_table_patcher.py`` (source SHA-256 recorded in the
Prompt 0017 design report): ``build_shift_table``, ``new_offset``,
``accumulated_shift_before``, ``new_target_offset`` and ``apply_replacements``.
The explicit table-repair orchestration follows that module's declared table
passes.  MC68000 decoding has been replaced with MC6809 branch, extended/immediate
absolute, PCR-indexed, pointer-table, relative-dispatch and vector encoders.

This module never guesses code or pointers. A variable layout is accepted only
when the caller supplies an evidence-backed, explicitly complete reference
inventory. Unknown bytes remain preserved segments, never free space.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import struct
from typing import Any, Iterable


SCHEMA_VERSION = "bpdx.mc6809-relocation.v1"


class RelocationError(RuntimeError):
    """Fail-closed relocation validation error."""


def parse_int(value: Any) -> int:
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value, 0)
        except ValueError as exc:
            raise RelocationError(f"invalid integer: {value!r}") from exc
    raise RelocationError(f"invalid integer type: {type(value).__name__}")


def hex_addr(value: int) -> str:
    return f"0x{value:04X}" if value <= 0xFFFF else f"0x{value:X}"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _bytes(value: str, context: str) -> bytes:
    try:
        return bytes.fromhex(value.replace(" ", ""))
    except ValueError as exc:
        raise RelocationError(f"invalid hex bytes for {context}") from exc


def _offset(address: int, base: int, size: int, width: int = 1) -> int:
    result = address - base
    if result < 0 or result + width > size:
        raise RelocationError(
            f"address range {hex_addr(address)}..{hex_addr(address + width)} "
            f"is outside image {hex_addr(base)}..{hex_addr(base + size)}"
        )
    return result


def _signed8(value: int) -> int:
    return value - 0x100 if value & 0x80 else value


def _signed16(value: int) -> int:
    return value - 0x10000 if value & 0x8000 else value


@dataclass(frozen=True)
class Replacement:
    identifier: str
    original_start: int
    original_end: int
    original_bytes: bytes
    replacement_bytes: bytes
    semantic_symbol: str
    feature_id: str
    rationale: str
    relocations: tuple[dict[str, Any], ...] = ()

    @property
    def delta(self) -> int:
        return len(self.replacement_bytes) - len(self.original_bytes)


@dataclass
class RelocationResult:
    output: bytes
    shifts: list[tuple[int, int]]
    replacements: list[Replacement]
    mappings: list[dict[str, Any]]
    repair_log: list[dict[str, Any]]
    coverage: dict[str, Any]
    replacement_log: list[dict[str, Any]]


@dataclass(frozen=True)
class BlockMove:
    identifier: str
    original_start: int
    original_end: int
    destination_start: int
    original_bytes: bytes
    semantic_symbol: str
    feature_id: str
    rationale: str

    @property
    def size(self) -> int:
        return self.original_end - self.original_start

    @property
    def destination_end(self) -> int:
        return self.destination_start + self.size


@dataclass
class BlockReorderResult:
    output: bytes
    blocks: list[BlockMove]
    mappings: list[dict[str, Any]]
    coverage: dict[str, Any]


def _contiguous_union(intervals: list[tuple[int, int]], context: str) -> tuple[int, int]:
    if not intervals:
        raise RelocationError(f"{context} has no intervals")
    ordered = sorted(intervals)
    cursor = ordered[0][0]
    start = cursor
    for interval_start, interval_end in ordered:
        if interval_end <= interval_start:
            raise RelocationError(f"{context} has a non-positive interval")
        if interval_start != cursor:
            relation = "overlap" if interval_start < cursor else "gap"
            raise RelocationError(
                f"{context} has an interval {relation} at {hex_addr(interval_start)}"
            )
        cursor = interval_end
    return start, cursor


def translate_reordered_address(address: int, blocks: list[BlockMove]) -> int:
    """Translate an immutable original address through a bounded block permutation."""
    matches = [
        block for block in blocks
        if block.original_start <= address < block.original_end
    ]
    if len(matches) > 1:
        raise RelocationError(f"ambiguous block mapping for {hex_addr(address)}")
    if not matches:
        return address
    block = matches[0]
    return block.destination_start + address - block.original_start


def reorder_blocks(
    image: bytes,
    source_base: int,
    raw_blocks: list[dict[str, Any]],
) -> BlockReorderResult:
    """Reorder complete adjacent blocks without changing any block's bytes.

    Source and destination intervals must cover the same contiguous bounded region.
    This prevents the operation from inventing free space or moving unrelated bytes.
    """
    image_end = source_base + len(image)
    blocks: list[BlockMove] = []
    identifiers: set[str] = set()
    for index, item in enumerate(raw_blocks):
        required = {
            "id",
            "original_start",
            "original_end_exclusive",
            "destination_start",
            "expected_hex",
            "semantic_symbol",
            "feature_id",
            "rationale",
        }
        missing = sorted(required - set(item))
        if missing:
            raise RelocationError(f"block {index} missing keys: {', '.join(missing)}")
        identifier = str(item["id"])
        if identifier in identifiers:
            raise RelocationError(f"duplicate block id: {identifier}")
        identifiers.add(identifier)
        original_start = parse_int(item["original_start"])
        original_end = parse_int(item["original_end_exclusive"])
        destination_start = parse_int(item["destination_start"])
        expected = _bytes(item["expected_hex"], f"block {identifier}")
        size = original_end - original_start
        if size <= 0 or len(expected) != size:
            raise RelocationError(f"block {identifier} range/byte length mismatch")
        _offset(original_start, source_base, len(image), size)
        _offset(destination_start, source_base, len(image), size)
        observed = image[original_start - source_base : original_end - source_base]
        if observed != expected:
            raise RelocationError(
                f"block {identifier} byte precondition failed at {hex_addr(original_start)}"
            )
        blocks.append(
            BlockMove(
                identifier=identifier,
                original_start=original_start,
                original_end=original_end,
                destination_start=destination_start,
                original_bytes=expected,
                semantic_symbol=str(item["semantic_symbol"]),
                feature_id=str(item["feature_id"]),
                rationale=str(item["rationale"]),
            )
        )

    source_region = _contiguous_union(
        [(block.original_start, block.original_end) for block in blocks],
        "block source layout",
    )
    destination_region = _contiguous_union(
        [(block.destination_start, block.destination_end) for block in blocks],
        "block destination layout",
    )
    if source_region != destination_region:
        raise RelocationError(
            "bounded block reorder source and destination regions differ: "
            f"{hex_addr(source_region[0])}..{hex_addr(source_region[1])} versus "
            f"{hex_addr(destination_region[0])}..{hex_addr(destination_region[1])}"
        )

    output = bytearray(image)
    for block in blocks:
        destination_offset = block.destination_start - source_base
        output[destination_offset : destination_offset + block.size] = block.original_bytes
    region_start, region_end = source_region
    if output[: region_start - source_base] != image[: region_start - source_base]:
        raise RelocationError("block reorder changed bytes before its bounded region")
    if output[region_end - source_base :] != image[region_end - source_base :]:
        raise RelocationError("block reorder changed bytes after its bounded region")
    for block in blocks:
        destination_offset = block.destination_start - source_base
        if output[destination_offset : destination_offset + block.size] != block.original_bytes:
            raise RelocationError(f"block {block.identifier} destination byte audit failed")

    mappings: list[dict[str, Any]] = []
    cursor = source_base
    for block in sorted(blocks, key=lambda value: value.original_start):
        if cursor < block.original_start:
            mappings.append(
                _simple_mapping(
                    cursor,
                    block.original_start,
                    cursor,
                    "unchanged",
                    f"ORIGINAL_{cursor:04X}_{block.original_start:04X}",
                    "original_preservation",
                    "Preserved original bytes outside the bounded block reorder.",
                )
            )
        mappings.append(
            _simple_mapping(
                block.original_start,
                block.original_end,
                block.destination_start,
                "relocated",
                block.semantic_symbol,
                block.feature_id,
                block.rationale,
                mapping_id=f"block:{block.identifier}",
            )
        )
        cursor = block.original_end
    if cursor < image_end:
        mappings.append(
            _simple_mapping(
                cursor,
                image_end,
                cursor,
                "unchanged",
                f"ORIGINAL_{cursor:04X}_{image_end:04X}",
                "original_preservation",
                "Preserved original bytes outside the bounded block reorder.",
            )
        )
    coverage = _coverage(mappings, len(image), len(output))
    return BlockReorderResult(bytes(output), blocks, mappings, coverage)


def _simple_mapping(
    original_start: int,
    original_end: int,
    destination_start: int,
    classification: str,
    semantic_symbol: str,
    feature_id: str,
    rationale: str,
    mapping_id: str | None = None,
) -> dict[str, Any]:
    size = original_end - original_start
    return {
        "mapping_id": mapping_id or f"layout:{original_start:04X}-{original_end:04X}",
        "semantic_symbol": semantic_symbol,
        "classification": classification,
        "cardinality": "one_to_one",
        "original": {
            "start": hex_addr(original_start),
            "end_exclusive": hex_addr(original_end),
        },
        "destination": {
            "start": hex_addr(destination_start),
            "end_exclusive": hex_addr(destination_start + size),
        },
        "feature_id": feature_id,
        "rationale": rationale,
    }


# Adapted from Rastan shift_table_patcher.py::build_shift_table. Baby Pac-Man
# addresses are CPU addresses, so source_base is subtracted before byte access.
def build_shift_table(
    raw_replacements: list[dict[str, Any]], image: bytes, source_base: int
) -> tuple[list[tuple[int, int]], list[Replacement]]:
    replacements: list[Replacement] = []
    prior_end = source_base
    image_end = source_base + len(image)
    for index, item in enumerate(sorted(raw_replacements, key=lambda value: parse_int(value["original_start"]))):
        required = {
            "id",
            "original_start",
            "original_end_exclusive",
            "expected_hex",
            "replacement_hex",
            "semantic_symbol",
            "feature_id",
            "rationale",
        }
        missing = sorted(required - set(item))
        if missing:
            raise RelocationError(f"replacement {index} missing keys: {', '.join(missing)}")
        start = parse_int(item["original_start"])
        end = parse_int(item["original_end_exclusive"])
        expected = _bytes(item["expected_hex"], f"replacement {item['id']} expected")
        replacement = _bytes(item["replacement_hex"], f"replacement {item['id']} output")
        if not (source_base <= start < end <= image_end):
            raise RelocationError(f"replacement {item['id']} is outside the source image")
        if start < prior_end:
            raise RelocationError(f"replacement {item['id']} overlaps an earlier replacement")
        if len(expected) != end - start:
            raise RelocationError(f"replacement {item['id']} expected length does not match its range")
        if not replacement:
            raise RelocationError(f"replacement {item['id']} is empty; use an explicit removed mapping stage")
        observed = image[start - source_base : end - source_base]
        if observed != expected:
            raise RelocationError(
                f"replacement {item['id']} original-byte precondition failed at {hex_addr(start)}: "
                f"expected {expected.hex()}, found {observed.hex()}"
            )
        replacements.append(
            Replacement(
                identifier=str(item["id"]),
                original_start=start,
                original_end=end,
                original_bytes=expected,
                replacement_bytes=replacement,
                semantic_symbol=str(item["semantic_symbol"]),
                feature_id=str(item["feature_id"]),
                rationale=str(item["rationale"]),
                relocations=tuple(item.get("relocations", ())),
            )
        )
        prior_end = end
    return [(item.original_start, item.delta) for item in replacements], replacements


# Copied in structure from Rastan shift_table_patcher.py::new_offset.
def new_offset(address: int, shifts: list[tuple[int, int]]) -> int:
    accumulated = 0
    for insertion_address, delta in shifts:
        if insertion_address <= address:
            accumulated += delta
        else:
            break
    return address + accumulated


# Copied in structure from Rastan
# shift_table_patcher.py::accumulated_shift_before.
def accumulated_shift_before(address: int, shifts: list[tuple[int, int]]) -> int:
    accumulated = 0
    for insertion_address, delta in shifts:
        if insertion_address < address:
            accumulated += delta
        else:
            break
    return accumulated


# Copied in structure from Rastan shift_table_patcher.py::new_target_offset.
def new_target_offset(address: int, shifts: list[tuple[int, int]]) -> int:
    return address + accumulated_shift_before(address, shifts)


# Adapted from Rastan shift_table_patcher.py::apply_replacements.
def apply_replacements(
    image: bytes, replacements: list[Replacement], source_base: int
) -> bytearray:
    if not replacements:
        return bytearray(image)
    output = bytearray()
    cursor = source_base
    for replacement in replacements:
        output.extend(image[cursor - source_base : replacement.original_start - source_base])
        output.extend(replacement.replacement_bytes)
        cursor = replacement.original_end
    output.extend(image[cursor - source_base :])
    return output


def validate_target_identity(
    target: int, replacements: list[Replacement], context: str
) -> None:
    """Reject a target inside a replaced instruction: it has no semantic successor."""
    for replacement in replacements:
        if replacement.original_start < target < replacement.original_end:
            raise RelocationError(
                f"{context} targets the interior {hex_addr(target)} of replacement "
                f"{replacement.identifier}"
            )


def encode_replacement_relocations(
    output: bytearray,
    replacements: list[Replacement],
    shifts: list[tuple[int, int]],
    source_base: int,
    source_size: int,
) -> list[dict[str, Any]]:
    """Encode references authored inside replacements from original target identities.

    Operand bytes must be zero placeholders in ``replacement_hex``, so an authored
    displacement can never silently bypass the final layout calculation.
    """
    log: list[dict[str, Any]] = []
    for replacement in replacements:
        destination_start = replacement.original_start + accumulated_shift_before(
            replacement.original_start, shifts
        )
        occupied: set[int] = set()
        for index, item in enumerate(replacement.relocations):
            context = f"replacement {replacement.identifier} relocation {index}"
            kind = str(item["type"])
            width = {"branch8": 1, "branch16": 2, "absolute16": 2}.get(kind)
            if width is None:
                raise RelocationError(f"{context} has unsupported type: {kind}")
            operand = int(item["operand_offset"])
            positions = set(range(operand, operand + width))
            if operand < 1 or operand + width > len(replacement.replacement_bytes):
                raise RelocationError(f"{context} operand is outside the replacement")
            if positions & occupied:
                raise RelocationError(f"{context} overlaps another relocation")
            occupied |= positions
            if any(replacement.replacement_bytes[operand : operand + width]):
                raise RelocationError(f"{context} operand placeholder is not zero")
            target = parse_int(item["target"])
            _offset(target, source_base, source_size)
            validate_target_identity(target, replacements, context)
            new_target = new_target_offset(target, shifts)
            offset = destination_start - source_base + operand
            if kind == "absolute16":
                struct.pack_into(">H", output, offset, new_target)
            else:
                # MC6809 relative operands end their instruction.
                displacement = new_target - (destination_start + operand + width)
                pack = _pack_signed8 if width == 1 else _pack_signed16
                pack(output, offset, displacement, context)
            log.append(
                {
                    "replacement_id": replacement.identifier,
                    "type": kind,
                    "operand_destination": hex_addr(destination_start + operand),
                    "target_original": hex_addr(target),
                    "target_destination": hex_addr(new_target),
                    "operand_hex": bytes(output[offset : offset + width]).hex(),
                }
            )
    return log


def build_layout_mappings(
    source_base: int,
    source_size: int,
    shifts: list[tuple[int, int]],
    replacements: list[Replacement],
) -> list[dict[str, Any]]:
    mappings: list[dict[str, Any]] = []
    cursor = source_base
    image_end = source_base + source_size

    def append_preserved(start: int, end: int) -> None:
        if end <= start:
            return
        destination_start = start + accumulated_shift_before(start, shifts)
        destination_end = destination_start + end - start
        classification = "unchanged" if destination_start == start else "relocated"
        mappings.append(
            {
                "mapping_id": f"layout:{start:04X}-{end:04X}",
                "semantic_symbol": f"ORIGINAL_{start:04X}_{end:04X}",
                "classification": classification,
                "cardinality": "one_to_one",
                "original": {"start": hex_addr(start), "end_exclusive": hex_addr(end)},
                "destination": {
                    "start": hex_addr(destination_start),
                    "end_exclusive": hex_addr(destination_end),
                },
                "feature_id": "original_preservation",
                "rationale": "Preserved original bytes; relocation changes placement, not semantic identity.",
            }
        )

    for replacement in replacements:
        append_preserved(cursor, replacement.original_start)
        destination_start = replacement.original_start + accumulated_shift_before(
            replacement.original_start, shifts
        )
        destination_end = destination_start + len(replacement.replacement_bytes)
        if len(replacement.replacement_bytes) == len(replacement.original_bytes):
            cardinality = "one_to_one"
        elif len(replacement.replacement_bytes) > len(replacement.original_bytes):
            cardinality = "one_to_many"
        else:
            cardinality = "many_to_one"
        mappings.append(
            {
                "mapping_id": f"replacement:{replacement.identifier}",
                "semantic_symbol": replacement.semantic_symbol,
                "classification": "replaced",
                "cardinality": cardinality,
                "original": {
                    "start": hex_addr(replacement.original_start),
                    "end_exclusive": hex_addr(replacement.original_end),
                },
                "destination": {
                    "start": hex_addr(destination_start),
                    "end_exclusive": hex_addr(destination_end),
                },
                "feature_id": replacement.feature_id,
                "rationale": replacement.rationale,
                "original_byte_precondition": {
                    "expected_hex": replacement.original_bytes.hex(),
                    "sha256": sha256_bytes(replacement.original_bytes),
                },
                "replacement_source": {
                    "kind": "inline_hex",
                    "replacement_id": replacement.identifier,
                    "sha256": sha256_bytes(replacement.replacement_bytes),
                },
                "size_delta": replacement.delta,
            }
        )
        cursor = replacement.original_end
    append_preserved(cursor, image_end)
    return mappings


def _validate_fixed_ranges(
    fixed_ranges: list[dict[str, Any]],
    replacements: list[Replacement],
    shifts: list[tuple[int, int]],
    image_base: int,
    image_size: int,
) -> None:
    for item in fixed_ranges:
        start = parse_int(item["start"])
        end = parse_int(item["end_exclusive"])
        _offset(start, image_base, image_size, end - start)
        for replacement in replacements:
            if max(start, replacement.original_start) < min(end, replacement.original_end):
                raise RelocationError(
                    f"replacement {replacement.identifier} overlaps fixed range {hex_addr(start)}..{hex_addr(end)}"
                )
        destination_start = start + accumulated_shift_before(start, shifts)
        destination_end = end + accumulated_shift_before(end, shifts)
        if destination_start != start or destination_end != end:
            raise RelocationError(
                f"fixed range {hex_addr(start)}..{hex_addr(end)} would move to "
                f"{hex_addr(destination_start)}..{hex_addr(destination_end)}"
            )


def _validate_instruction(
    image: bytes, image_base: int, reference: dict[str, Any]
) -> tuple[int, bytes]:
    source = parse_int(reference["source"])
    expected = _bytes(reference["expected_hex"], f"reference {reference['id']}")
    source_offset = _offset(source, image_base, len(image), len(expected))
    observed = image[source_offset : source_offset + len(expected)]
    if observed != expected:
        raise RelocationError(
            f"reference {reference['id']} instruction precondition failed: "
            f"expected {expected.hex()}, found {observed.hex()}"
        )
    return source, expected


def _validate_target(expected: int, declared: int, reference_id: str) -> None:
    if expected != declared:
        raise RelocationError(
            f"reference {reference_id} encoded target {hex_addr(expected)} "
            f"does not match declared target {hex_addr(declared)}"
        )


def _pack_signed8(output: bytearray, offset: int, value: int, context: str) -> None:
    if not -128 <= value <= 127:
        raise RelocationError(f"{context} signed 8-bit displacement overflow: {value}")
    output[offset] = value & 0xFF


def _pack_signed16(output: bytearray, offset: int, value: int, context: str) -> None:
    if not -32768 <= value <= 32767:
        raise RelocationError(f"{context} signed 16-bit displacement overflow: {value}")
    struct.pack_into(">h", output, offset, value)


def _repair_instruction_reference(
    output: bytearray,
    image: bytes,
    image_base: int,
    output_base: int,
    image_end: int,
    shifts: list[tuple[int, int]],
    reference: dict[str, Any],
) -> dict[str, Any]:
    source, expected = _validate_instruction(image, image_base, reference)
    destination_source = source + accumulated_shift_before(source, shifts)
    destination_offset = _offset(destination_source, output_base, len(output), len(expected))
    if bytes(output[destination_offset : destination_offset + len(expected)]) != expected:
        raise RelocationError(
            f"reference {reference['id']} shifted instruction bytes no longer match before repair"
        )
    kind = str(reference["type"])
    declared_target = parse_int(reference["target"])
    instruction_size = int(reference.get("instruction_size", len(expected)))
    operand_offset = int(reference.get("operand_offset", 1))
    target_space = str(reference.get("target_space", "rom"))
    old_encoded_target: int

    if kind in {"branch8", "branch16", "pcr8", "pcr16"}:
        if target_space != "rom" or not image_base <= declared_target < image_end:
            raise RelocationError(
                f"reference {reference['id']} requires an in-image ROM target"
            )

    if kind == "branch8":
        if len(expected) != 2 or not (expected[0] == 0x8D or 0x20 <= expected[0] <= 0x2F):
            raise RelocationError(f"reference {reference['id']} is not an MC6809 short branch")
        old_encoded_target = source + 2 + _signed8(expected[1])
        _validate_target(old_encoded_target, declared_target, reference["id"])
        new_target = new_target_offset(declared_target, shifts)
        new_value = new_target - (destination_source + 2)
        _pack_signed8(output, destination_offset + 1, new_value, f"reference {reference['id']}")
    elif kind == "branch16":
        if len(expected) == 3 and expected[0] in (0x16, 0x17):
            displacement_offset = 1
        elif len(expected) == 4 and expected[0] == 0x10 and 0x21 <= expected[1] <= 0x2F:
            displacement_offset = 2
        else:
            raise RelocationError(f"reference {reference['id']} is not an MC6809 long branch")
        old_disp = _signed16(int.from_bytes(expected[displacement_offset : displacement_offset + 2], "big"))
        old_encoded_target = source + len(expected) + old_disp
        _validate_target(old_encoded_target, declared_target, reference["id"])
        new_target = new_target_offset(declared_target, shifts)
        new_value = new_target - (destination_source + len(expected))
        _pack_signed16(
            output,
            destination_offset + displacement_offset,
            new_value,
            f"reference {reference['id']}",
        )
    elif kind == "absolute16":
        if operand_offset < 1 or operand_offset + 2 > len(expected):
            raise RelocationError(f"reference {reference['id']} has invalid absolute operand offset")
        old_encoded_target = int.from_bytes(expected[operand_offset : operand_offset + 2], "big")
        _validate_target(old_encoded_target, declared_target, reference["id"])
        if target_space == "rom":
            if not image_base <= declared_target < image_end:
                raise RelocationError(f"reference {reference['id']} declares an out-of-image ROM target")
            new_target = new_target_offset(declared_target, shifts)
            if not 0 <= new_target <= 0xFFFF:
                raise RelocationError(f"reference {reference['id']} relocated 16-bit target overflow")
            struct.pack_into(">H", output, destination_offset + operand_offset, new_target)
        else:
            new_target = declared_target
    elif kind in ("pcr8", "pcr16"):
        postbyte_offset = int(reference.get("postbyte_offset", 1))
        if not 0 <= postbyte_offset < len(expected):
            raise RelocationError(f"reference {reference['id']} has invalid indexed postbyte offset")
        postbyte = expected[postbyte_offset]
        allowed = (0x8C, 0x9C) if kind == "pcr8" else (0x8D, 0x9D)
        if postbyte not in allowed:
            raise RelocationError(
                f"reference {reference['id']} has non-PCR MC6809 postbyte 0x{postbyte:02X}"
            )
        width = 1 if kind == "pcr8" else 2
        if operand_offset + width > len(expected):
            raise RelocationError(f"reference {reference['id']} has invalid PCR operand offset")
        raw_disp = int.from_bytes(expected[operand_offset : operand_offset + width], "big")
        old_disp = _signed8(raw_disp) if width == 1 else _signed16(raw_disp)
        old_encoded_target = source + instruction_size + old_disp
        _validate_target(old_encoded_target, declared_target, reference["id"])
        new_target = new_target_offset(declared_target, shifts)
        new_value = new_target - (destination_source + instruction_size)
        if width == 1:
            _pack_signed8(output, destination_offset + operand_offset, new_value, f"reference {reference['id']}")
        else:
            _pack_signed16(output, destination_offset + operand_offset, new_value, f"reference {reference['id']}")
    else:
        raise RelocationError(f"unsupported MC6809 instruction reference type: {kind}")

    new_bytes = bytes(output[destination_offset : destination_offset + len(expected)])
    changed = new_bytes != expected
    return {
        "reference_id": reference["id"],
        "type": kind,
        "source_original": hex_addr(source),
        "source_destination": hex_addr(destination_source),
        "target_space": target_space,
        "target_original": hex_addr(declared_target),
        "target_destination": hex_addr(new_target),
        "original_bytes": expected.hex(),
        "output_bytes": new_bytes.hex(),
        "status": "repaired" if changed else ("preserved_external" if target_space != "rom" else "already_correct"),
    }


def _repair_table_reference(
    output: bytearray,
    image: bytes,
    image_base: int,
    output_base: int,
    shifts: list[tuple[int, int]],
    reference: dict[str, Any],
) -> list[dict[str, Any]]:
    table_source = parse_int(reference["source"])
    targets = reference.get("targets")
    if not isinstance(targets, list) or not targets:
        raise RelocationError(f"table reference {reference['id']} requires explicit targets")
    stride = int(reference.get("entry_stride", 2))
    pointer_offset = int(reference.get("pointer_offset", 0))
    if stride < 2 or pointer_offset < 0 or pointer_offset + 2 > stride:
        raise RelocationError(f"table reference {reference['id']} has invalid stride/offset")
    table_destination = table_source + accumulated_shift_before(table_source, shifts)
    kind = str(reference["type"])
    if kind == "vector_table16" and table_destination != table_source:
        raise RelocationError(f"fixed vector table {reference['id']} would move")
    log: list[dict[str, Any]] = []
    for index, target_item in enumerate(targets):
        original_entry = table_source + index * stride + pointer_offset
        destination_entry = table_destination + index * stride + pointer_offset
        original_offset = _offset(original_entry, image_base, len(image), 2)
        destination_offset = _offset(destination_entry, output_base, len(output), 2)
        observed = int.from_bytes(image[original_offset : original_offset + 2], "big")
        declared_target = parse_int(target_item["address"])
        target_space = str(target_item.get("space", "rom"))
        if kind == "dispatch_relative16":
            if target_space != "rom":
                raise RelocationError(
                    f"{reference['id']}[{index}] relative dispatch target must be ROM"
                )
            encoded_target = table_source + _signed16(observed)
            _validate_target(encoded_target, declared_target, f"{reference['id']}[{index}]")
            new_target = new_target_offset(declared_target, shifts)
            new_value = new_target - table_destination
            _pack_signed16(output, destination_offset, new_value, f"{reference['id']}[{index}]")
        else:
            _validate_target(observed, declared_target, f"{reference['id']}[{index}]")
            new_target = (
                new_target_offset(declared_target, shifts) if target_space == "rom" else declared_target
            )
            if not 0 <= new_target <= 0xFFFF:
                raise RelocationError(f"{reference['id']}[{index}] relocated target overflow")
            struct.pack_into(">H", output, destination_offset, new_target)
        output_value = int.from_bytes(output[destination_offset : destination_offset + 2], "big")
        log.append(
            {
                "reference_id": f"{reference['id']}[{index}]",
                "type": kind,
                "source_original": hex_addr(original_entry),
                "source_destination": hex_addr(destination_entry),
                "target_space": target_space,
                "target_original": hex_addr(declared_target),
                "target_destination": hex_addr(new_target),
                "original_bytes": observed.to_bytes(2, "big").hex(),
                "output_bytes": output_value.to_bytes(2, "big").hex(),
                "status": "repaired" if output_value != observed else "already_correct",
            }
        )
    return log


def repair_references(
    output: bytearray,
    image: bytes,
    image_base: int,
    shifts: list[tuple[int, int]],
    references: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    output_base = image_base
    image_end = image_base + len(image)
    identifiers: set[str] = set()
    log: list[dict[str, Any]] = []
    for reference in references:
        identifier = str(reference.get("id", ""))
        if not identifier or identifier in identifiers:
            raise RelocationError("reference IDs must be present and unique")
        identifiers.add(identifier)
        kind = str(reference.get("type", ""))
        if kind in {"pointer_table16", "dispatch_table16", "dispatch_relative16", "vector_table16"}:
            log.extend(
                _repair_table_reference(
                    output, image, image_base, output_base, shifts, reference
                )
            )
        else:
            log.append(
                _repair_instruction_reference(
                    output,
                    image,
                    image_base,
                    output_base,
                    image_end,
                    shifts,
                    reference,
                )
            )
    return log


def _coverage(
    mappings: list[dict[str, Any]], input_size: int, output_size: int
) -> dict[str, Any]:
    original_total = sum(
        parse_int(item["original"]["end_exclusive"]) - parse_int(item["original"]["start"])
        for item in mappings
    )
    destination_total = sum(
        parse_int(item["destination"]["end_exclusive"])
        - parse_int(item["destination"]["start"])
        for item in mappings
    )
    if original_total != input_size or destination_total != output_size:
        raise RelocationError(
            f"layout coverage failure: input {original_total}/{input_size}, output {destination_total}/{output_size}"
        )
    for endpoint in ("original", "destination"):
        intervals = sorted(
            (parse_int(item[endpoint]["start"]), parse_int(item[endpoint]["end_exclusive"]))
            for item in mappings
        )
        for prior, current in zip(intervals, intervals[1:]):
            if prior[1] != current[0]:
                raise RelocationError(
                    f"{endpoint} layout is not contiguous at {hex_addr(prior[1])}/{hex_addr(current[0])}"
                )
    return {
        "input_bytes": input_size,
        "input_accounted_bytes": original_total,
        "output_bytes": output_size,
        "output_accounted_bytes": destination_total,
        "gaps": [],
        "overlaps": [],
    }


def relocate_image(image: bytes, spec: dict[str, Any]) -> RelocationResult:
    if spec.get("schema_version") != SCHEMA_VERSION:
        raise RelocationError(f"unsupported relocation schema: {spec.get('schema_version')!r}")
    image_spec = spec.get("image", {})
    image_base = parse_int(image_spec["cpu_start"])
    image_end = parse_int(image_spec["cpu_end_exclusive"])
    if image_end - image_base != len(image):
        raise RelocationError("relocation image range does not match input length")
    expected_hash = str(image_spec["sha256"])
    actual_hash = sha256_bytes(image)
    if actual_hash != expected_hash:
        raise RelocationError(
            f"relocation input SHA-256 mismatch: expected {expected_hash}, got {actual_hash}"
        )
    if image_spec.get("reference_inventory_complete") is not True:
        raise RelocationError("variable relocation requires an explicitly complete reference inventory")
    evidence = image_spec.get("reference_inventory_evidence")
    if not isinstance(evidence, list) or not evidence:
        raise RelocationError("complete reference inventory requires non-empty evidence provenance")

    shifts, replacements = build_shift_table(spec.get("replacements", []), image, image_base)
    output = apply_replacements(image, replacements, image_base)
    if not shifts:
        if output != image:
            raise RelocationError("no-op relocation changed the image")
    _validate_fixed_ranges(
        spec.get("fixed_ranges", []), replacements, shifts, image_base, len(image)
    )
    for reference in spec.get("references", []):
        targets = [reference["target"]] if "target" in reference else [
            entry["address"] for entry in reference.get("targets", [])
            if entry.get("space", "rom") == "rom"
        ]
        if reference.get("target_space", "rom") == "rom":
            for target in targets:
                validate_target_identity(
                    parse_int(target), replacements, f"reference {reference.get('id')}"
                )
    replacement_log = encode_replacement_relocations(
        output, replacements, shifts, image_base, len(image)
    )
    repair_log = repair_references(
        output, image, image_base, shifts, spec.get("references", [])
    )
    mappings = build_layout_mappings(image_base, len(image), shifts, replacements)
    coverage = _coverage(mappings, len(image), len(output))
    if image_spec.get("fixed_output_size") is True and len(output) != len(image):
        raise RelocationError("fixed-size image has a non-zero final layout delta")
    return RelocationResult(
        output=bytes(output),
        shifts=shifts,
        replacements=replacements,
        mappings=mappings,
        repair_log=repair_log,
        coverage=coverage,
        replacement_log=replacement_log,
    )


def map_document(
    result: RelocationResult,
    spec: dict[str, Any],
    direction: str,
    source_commit: str,
) -> dict[str, Any]:
    mappings = []
    for item in result.mappings:
        copy = json.loads(json.dumps(item))
        for endpoint_name in ("original", "destination"):
            copy[endpoint_name]["cpu"] = spec["image"].get("cpu", "fixture_mc6809")
            copy[endpoint_name]["address_space"] = spec["image"].get("address_space", "program")
        mappings.append(copy)
    if direction == "reverse":
        mappings.sort(key=lambda item: parse_int(item["destination"]["start"]))
    return {
        "schema_version": "bpdx.generated-address-map.v1",
        "direction": direction,
        "build": {
            "spec_id": spec.get("spec_id", "mc6809-relocation"),
            "spec_sha256": sha256_bytes(
                (json.dumps(spec, sort_keys=True, separators=(",", ":")) + "\n").encode()
            ),
            "profile": spec.get("profile", "fixture"),
            "source_commit": source_commit,
            "input_sha256": spec["image"]["sha256"],
            "output_sha256": sha256_bytes(result.output),
        },
        "mappings": mappings,
        "coverage": result.coverage,
    }


def provenance_records(
    result: RelocationResult, spec: dict[str, Any]
) -> Iterable[dict[str, Any]]:
    output_base = parse_int(spec["image"]["cpu_start"])
    replacement_by_mapping = {
        f"replacement:{item.identifier}": item for item in result.replacements
    }
    for mapping in result.mappings:
        destination_start = parse_int(mapping["destination"]["start"])
        destination_end = parse_int(mapping["destination"]["end_exclusive"])
        original_start = parse_int(mapping["original"]["start"])
        original_end = parse_int(mapping["original"]["end_exclusive"])
        replacement = replacement_by_mapping.get(mapping["mapping_id"])
        for address in range(destination_start, destination_end):
            offset = address - destination_start
            record: dict[str, Any] = {
                "destination_cpu_address": hex_addr(address),
                "destination_combined_offset": hex_addr(address - output_base),
                "output_byte": f"{result.output[address - output_base]:02x}",
                "classification": mapping["classification"],
                "semantic_symbol": mapping["semantic_symbol"],
                "feature_id": mapping["feature_id"],
            }
            if replacement is None:
                record["sources"] = [{"original_cpu_address": hex_addr(original_start + offset)}]
            else:
                record["replacement_source"] = mapping["replacement_source"]
                if original_start + offset < original_end:
                    record["sources"] = [{"original_cpu_address": hex_addr(original_start + offset)}]
                else:
                    record["sources"] = []
            yield record
