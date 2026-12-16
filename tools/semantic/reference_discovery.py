#!/usr/bin/env python3
"""Automatic, fail-closed MC6809 reference discovery for a bounded moved window.

Completeness argument: a static reference into the window is either a 16-bit word or
a relative displacement. Every big-endian word in the image whose value lies in the
window, and every relative/PCR decode at a non-code offset that reaches it, must be
explained by a verified instruction operand, a declared dispatch table, or a reviewed
non-reference record. Anything unexplained, or any stale record, rejects the build.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from mc6809_decoder import DecodeError, Instruction, decode


VECTOR_START = 0xFFF0


class DiscoveryError(RuntimeError):
    """The reference inventory could not be proven complete."""


@dataclass(frozen=True)
class DispatchTable:
    identifier: str
    start: int
    targets: tuple[int, ...]
    dispatch_site: int

    @property
    def end(self) -> int:
        return self.start + 2 * len(self.targets)


def word(image: bytes, base: int, address: int) -> int:
    return int.from_bytes(image[address - base:address - base + 2], "big")


def load_tables(image: bytes, base: int, records: list[dict[str, Any]]) -> list[DispatchTable]:
    tables = []
    for item in records:
        start, count = int(item["start"], 0), int(item["entry_count"])
        site, loader = int(item["dispatch_site"], 0), int(item["base_loader"], 0)
        for address, expected in ((site, item["dispatch_hex"]), (loader, item["base_loader_hex"])):
            raw = bytes.fromhex(expected)
            if image[address - base:address - base + len(raw)] != raw:
                raise DiscoveryError(f"table {item['id']} evidence bytes changed at {address:04X}")
        loaded = decode(image, base, loader)
        if loaded.target_kind != "immediate16" or loaded.target != start:
            raise DiscoveryError(f"table {item['id']} loader does not load its base")
        if not decode(image, base, site).is_computed_transfer:
            raise DiscoveryError(f"table {item['id']} site is not a computed transfer")
        tables.append(DispatchTable(
            item["id"], start, tuple(word(image, base, start + 2 * n) for n in range(count)), site,
        ))
    return tables


def traverse(image: bytes, base: int, tables: list[DispatchTable]) -> dict[int, Instruction]:
    """Follow all control flow from the CPU vectors and declared tables."""
    end = base + len(image)
    pending = [word(image, base, address) for address in range(VECTOR_START, 0x10000, 2)]
    for table in tables:
        pending.extend(table.targets)
    sites = {table.dispatch_site for table in tables}
    found: dict[int, Instruction] = {}
    while pending:
        address = pending.pop()
        while address not in found:
            if not base <= address < end:
                raise DiscoveryError(f"control flow leaves ROM at {address:04X}")
            try:
                item = decode(image, base, address)
            except DecodeError as exc:
                raise DiscoveryError(str(exc)) from exc
            found[address] = item
            if item.mnemonic in {"TFR", "EXG"} and 5 in (item.postbyte >> 4, item.postbyte & 15):
                raise DiscoveryError(f"unresolved PC transfer at {address:04X}")
            if item.is_computed_transfer:
                if item.target_kind == "extended_indirect" and item.target >= VECTOR_START:
                    pending.append(word(image, base, item.target))
                elif address not in sites:
                    raise DiscoveryError(f"undeclared computed transfer at {address:04X}")
            elif item.is_branch or item.mnemonic in {"JMP", "JSR"}:
                if item.mode == "direct":
                    raise DiscoveryError(f"direct-page transfer at {address:04X}")
                pending.append(item.target)
            if item.ends_flow:
                break
            address = item.end
    owner: dict[int, int] = {}
    for item in found.values():
        for address in range(item.address, item.end):
            if address in owner:
                raise DiscoveryError(f"overlapping instruction streams at {address:04X}")
            owner[address] = item.address
    for table in tables:
        if any(address in owner for address in range(table.start, table.end)):
            raise DiscoveryError(f"table {table.identifier} overlaps code")
    return found


def _relative_decodes(image: bytes, base: int, address: int) -> list[tuple[str, int]]:
    """Every relative/PCR interpretation possible at one otherwise unclassified byte."""
    data = image[address - base:address - base + 4].ljust(4, b"\0")
    results = []

    def add(kind: str, operand: int, width: int) -> None:
        if address - base + operand + width <= len(image):
            value = int.from_bytes(data[operand:operand + width], "big", signed=True)
            results.append((kind, (address + operand + width + value) & 0xFFFF))

    if data[0] == 0x8D or 0x20 <= data[0] <= 0x2F:
        add("branch8", 1, 1)
    if data[0] in (0x16, 0x17):
        add("branch16", 1, 2)
    if data[0] == 0x10 and 0x21 <= data[1] <= 0x2F:
        add("branch16", 2, 2)
    if data[0] in (0x8C, 0x9C):
        add("pcr8", 1, 1)
    if data[0] in (0x8D, 0x9D):
        add("pcr16", 1, 2)
    return results


def discover(
    image: bytes, base: int, window: tuple[int, int],
    instructions: dict[int, Instruction], tables: list[DispatchTable],
    reviewed: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Return engine reference records plus an auditable classification of all hits."""
    start, end = window
    owner = {address: item for item in instructions.values()
             for address in range(item.address, item.end)}
    entries = {table.start + 2 * n: (table, n)
               for table in tables for n in range(len(table.targets))}
    declared = {(int(item["address"], 0), item["kind"], int(item["apparent_target"], 0)): item
                for item in reviewed}
    used = set()
    raw_hits = []

    def review(address: int, kind: str, target: int) -> str:
        key = (address, kind, target)
        if key not in declared:
            raise DiscoveryError(
                f"unexplained {kind} candidate at {address:04X} -> {target:04X}")
        used.add(key)
        return declared[key]["evidence"]

    for address in range(base, base + len(image) - 1):
        target = word(image, base, address)
        if not start <= target < end:
            continue
        item = owner.get(address)
        evidence = None
        if item is not None:
            if item.target_kind in {"extended", "immediate16", "extended_indirect"} and \
                    address == item.address + item.operand_offset:
                status = "instruction_operand"
            else:
                status = "code_bytes_not_an_operand"
        elif address in entries:
            status = "dispatch_table_entry"
        else:
            status = "reviewed_non_reference"
            evidence = review(address, "word16", target)
        raw_hits.append({"address": f"0x{address:04X}", "value": f"0x{target:04X}",
                         "status": status, "evidence": evidence})

    relative_hits = []
    for address in range(base, base + len(image)):
        if address in owner:
            continue
        for kind, target in _relative_decodes(image, base, address):
            if start <= target < end:
                relative_hits.append({
                    "address": f"0x{address:04X}", "kind": kind, "value": f"0x{target:04X}",
                    "status": "reviewed_non_reference", "evidence": review(address, kind, target)})
    stale = sorted(set(declared) - used)
    if stale:
        raise DiscoveryError(f"stale reviewed non-reference records: {stale}")

    references = []
    external_operands = 0
    for address, item in sorted(instructions.items()):
        if item.target is None:
            continue
        inside = start <= item.address < end
        into = start <= item.target < end
        relative = item.target_kind in {"branch8", "branch16", "pcr8", "pcr16"}
        if inside and not relative and not into:
            external_operands += 1
        if not (into or (inside and relative)):
            continue
        record = {
            "id": f"ref-{address:04X}",
            "type": "absolute16" if item.target_kind in {"extended", "immediate16", "extended_indirect"}
            else item.target_kind,
            "source": f"0x{address:04X}", "target": f"0x{item.target:04X}",
            "instruction_size": item.size, "operand_offset": item.operand_offset,
            "expected_hex": item.raw.hex(),
        }
        if item.target_kind in {"pcr8", "pcr16"}:
            record["postbyte_offset"] = item.operand_offset - 1
        references.append(record)
    for table in tables:
        if start <= table.start < end or any(start <= target < end for target in table.targets):
            references.append({
                "id": f"table-{table.identifier}", "type": "dispatch_table16",
                "source": f"0x{table.start:04X}",
                "targets": [{"address": f"0x{target:04X}", "space": "rom"} for target in table.targets],
            })

    def count(status: str) -> int:
        return sum(item["status"] == status for item in raw_hits)

    summary = {
        "window": {"start": f"0x{start:04X}", "end_exclusive": f"0x{end:04X}"},
        "verified_instructions": len(instructions),
        "verified_instruction_bytes": len(owner),
        "raw_word_candidates": len(raw_hits),
        "raw_instruction_operands": count("instruction_operand"),
        "raw_dispatch_entries": count("dispatch_table_entry"),
        "raw_code_bytes_not_operands": count("code_bytes_not_an_operand"),
        "raw_reviewed_non_references": count("reviewed_non_reference"),
        "relative_candidates_in_non_code": len(relative_hits),
        "branch8_references": sum(item["type"] == "branch8" for item in references),
        "absolute16_references": sum(item["type"] == "absolute16" for item in references),
        "other_instruction_references": sum(
            item["type"] in {"branch16", "pcr8", "pcr16"} for item in references),
        "dispatch_tables": sum(item["type"] == "dispatch_table16" for item in references),
        "dispatch_table_entries": sum(len(item.get("targets", ())) for item in references),
        "unaffected_external_operands_in_window": external_operands,
        "unexplained_candidates": 0,
    }
    return references, {"summary": summary, "raw_words": raw_hits, "relative": relative_hits}


def check_ghidra(
    xrefs: list[dict[str, Any]], window: tuple[int, int],
    instructions: dict[int, Instruction], tables: list[DispatchTable],
) -> dict[str, int]:
    """Require Ghidra's window xrefs and the decoder's to agree in both directions."""
    start, end = window
    sites = {table.dispatch_site: table for table in tables}
    flow, explained = set(), 0
    for row in xrefs:
        source, target = row["source_address"], row["target_address"]
        if target is None or not start <= target < end or source is None:
            continue
        if row["type"] in {"CONDITIONAL_JUMP", "UNCONDITIONAL_JUMP", "UNCONDITIONAL_CALL"}:
            flow.add((source, target))
        elif source in sites and (target == sites[source].start or target in sites[source].targets):
            explained += 1
        else:
            raise DiscoveryError(f"unexplained Ghidra {row['type']} xref {source:04X} -> {target:04X}")
    decoded = {(address, item.target) for address, item in instructions.items()
               if item.target is not None and start <= item.target < end
               and (item.is_branch or item.mnemonic in {"JMP", "JSR"})}
    if flow != decoded:
        raise DiscoveryError(f"Ghidra/decoder disagreement: {sorted(flow ^ decoded)}")
    return {"control_flow_xrefs_matched": len(flow), "dispatch_xrefs_matched": explained}
