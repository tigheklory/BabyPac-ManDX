#!/usr/bin/env python3
"""Read-only evidence gate for applying variable relocation to the original Vidiot ROM."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/semantic"))
import rom_remapper  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ROOT / "roms/babypac.zip")
    parser.add_argument("--ghidra-artifacts", type=Path, default=ROOT / "artifacts/ghidra/vidiot-set1")
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "artifacts/semantic/vidiot-set1-relocation-readiness.json",
    )
    args = parser.parse_args()

    semantic_spec = rom_remapper.read_json(ROOT / "specs/semantic/vidiot_set1.json")
    original, _, archive_hash = rom_remapper.load_archive(semantic_spec, args.archive)
    stats_path = args.ghidra_artifacts / "stats.json"
    xrefs_path = args.ghidra_artifacts / "xrefs.tsv"
    f9dasm_path = args.ghidra_artifacts / "reference/vidiot_f9dasm.asm"
    for required in (stats_path, xrefs_path, f9dasm_path):
        if not required.is_file():
            raise SystemExit(f"missing current analysis artifact; run make decompile-vidiot: {required}")
    stats = json.loads(stats_path.read_text(encoding="utf-8"))
    if stats.get("input_sha256") != semantic_spec["identity"]["combined_image"]["sha256"]:
        raise SystemExit("Ghidra analysis input hash does not match the canonical set-1 image")
    rows = list(csv.DictReader(xrefs_path.open(encoding="utf-8"), delimiter="\t"))
    type_counts: dict[str, int] = {}
    rom_target_rows = 0
    external_target_rows = 0
    for row in rows:
        type_counts[row["type"]] = type_counts.get(row["type"], 0) + 1
        target_text = row.get("to", "")
        if not target_text:
            continue
        try:
            target = int(target_text, 16)
        except ValueError:
            continue
        if 0x8000 <= target <= 0xFFFF:
            rom_target_rows += 1
        else:
            external_target_rows += 1

    vectors = []
    for address in range(0xFFF0, 0x10000, 2):
        offset = address - 0x8000
        target = int.from_bytes(original[offset : offset + 2], "big")
        vectors.append(
            {
                "vector_address": f"0x{address:04X}",
                "target": f"0x{target:04X}",
                "target_in_vidiot_rom": 0x8000 <= target <= 0xFFFF,
            }
        )

    report = {
        "schema_version": "bpdx.vidiot-relocation-readiness.v1",
        "archive_sha256": archive_hash,
        "image_sha256": semantic_spec["identity"]["combined_image"]["sha256"],
        "evidence": {
            "ghidra_stats": str(stats_path.relative_to(ROOT)),
            "ghidra_xrefs": str(xrefs_path.relative_to(ROOT)),
            "f9dasm_listing": str(f9dasm_path.relative_to(ROOT)),
            "ghidra_language": stats.get("language"),
            "functions": stats.get("functions_discovered"),
            "executable_bytes": stats.get("executable_bytes"),
            "data_bytes": stats.get("data_bytes"),
            "unclassified_bytes": stats.get("unclassified_bytes"),
            "xref_rows": len(rows),
            "rom_target_xref_rows": rom_target_rows,
            "external_target_xref_rows": external_target_rows,
            "xref_type_counts": dict(sorted(type_counts.items())),
        },
        "fixed_interrupt_vectors": {
            "range": "0xFFF0-0xFFFF",
            "entries": vectors,
            "must_remain_at_fixed_locations": True,
        },
        "gate": {
            "reference_inventory_complete": False,
            "production_variable_relocation_allowed": False,
            "original_relocation_attempted": True,
            "bounded_original_experiment": {
                "spec": "specs/semantic/experiments/0019_sat_accessor_swap.json",
                "range": "0xBC5B-0xBC6E",
                "reference_inventory_complete_for_range": True,
                "production_profile_enabled": False,
            },
            "reasons": [
                "Prompt 0019 proves one bounded range; it does not make the global original-ROM reference inventory complete.",
                "Ghidra cross-references cover classified instructions/data only and are not a proof of every embedded ROM pointer elsewhere.",
                f"{stats.get('unclassified_bytes')} original ROM bytes remain unclassified and must be preserved, not treated as free space.",
                "Computed references, mixed code/data tables and PCR-indexed uses require explicit instruction-level evidence before a complete inventory can be asserted.",
                "Any non-zero shift before 0xFFF0 must be balanced before the fixed MC6809 vector window.",
            ],
        },
        "safe_progress": {
            "canonical_hash_verified": True,
            "ghidra_input_hash_correlated": True,
            "f9dasm_listing_present": True,
            "fixed_vectors_recorded": True,
            "next_evidence_unit": "After manual Prompt 0019 gameplay verification, prove a second bounded original range with an interior or table reference before broadening relocation support.",
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
