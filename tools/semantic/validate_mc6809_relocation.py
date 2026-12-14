#!/usr/bin/env python3
"""Assemble, relocate and independently validate the Prompt 0017 MC6809 fixture."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import mc6809_relocator as relocator


ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = ROOT / "tests/fixtures/semantic"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_tool(explicit: str | None, patterns: list[str], command: str) -> Path:
    if explicit:
        path = Path(explicit)
        if path.is_file() and os.access(path, os.X_OK):
            return path.resolve()
        raise RuntimeError(f"tool is not executable: {path}")
    for pattern in patterns:
        for path in sorted(ROOT.glob(pattern)):
            if path.is_file() and os.access(path, os.X_OK):
                return path.resolve()
    found = shutil.which(command)
    if found:
        return Path(found).resolve()
    raise RuntimeError(f"required tool not found: {command}")


def run(command: list[str], cwd: Path = ROOT) -> None:
    result = subprocess.run(command, cwd=cwd, text=True, capture_output=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(
            f"command failed ({result.returncode}): {' '.join(command)}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )


def git_commit() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, capture_output=True, check=False
    )
    if result.returncode != 0:
        raise RuntimeError("cannot determine source commit")
    return result.stdout.strip()


def json_write(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def assemble(lwasm: Path, source: Path, output: Path) -> None:
    run(
        [
            str(lwasm),
            "--6809",
            "--format=raw",
            f"--output={output}",
            f"--list={output.with_suffix('.lst')}",
            f"--map={output.with_suffix('.map')}",
            "--symbols",
            str(source),
        ]
    )
    map_path = output.with_suffix(".map")
    map_path.write_text(
        map_path.read_text(encoding="utf-8").replace(str(output), output.name),
        encoding="utf-8",
    )


def disassemble(f9dasm: Path, binary: Path, output: Path) -> None:
    run(
        [
            str(f9dasm),
            "-offset",
            "8000",
            "-begin",
            "8000",
            "-end",
            "80ff",
            "-out",
            str(output),
            str(binary),
        ]
    )
    output.write_text(
        output.read_text(encoding="utf-8").replace(str(binary), binary.name),
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/semantic/mc6809-relocation-fixture")
    parser.add_argument("--lwasm")
    parser.add_argument("--f9dasm")
    parser.add_argument("--source-commit")
    args = parser.parse_args()

    lwasm = find_tool(
        args.lwasm,
        [".tools/lwtools-*/bin/lwasm"],
        "lwasm",
    )
    f9dasm = find_tool(
        args.f9dasm,
        [".tools/f9dasm-*/bin/f9dasm"],
        "f9dasm",
    )
    source_commit = args.source_commit or git_commit()
    spec_path = FIXTURE_DIR / "mc6809_relocation_fixture.json"
    source_path = FIXTURE_DIR / "mc6809_relocation_fixture.asm"
    expected_source_path = FIXTURE_DIR / "mc6809_relocation_expected.asm"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))

    output_parent = args.output.resolve().parent
    output_parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".mc6809-relocation-stage-", dir=output_parent))
    try:
        original_path = stage / "original.bin"
        expected_path = stage / "expected.bin"
        relocated_path = stage / "relocated.bin"
        assemble(lwasm, source_path, original_path)
        assemble(lwasm, expected_source_path, expected_path)
        original = original_path.read_bytes()
        result = relocator.relocate_image(original, spec)
        second = relocator.relocate_image(original, spec)
        if result.output != second.output or result.repair_log != second.repair_log:
            raise RuntimeError("relocation output or repair report is non-deterministic")
        relocated_path.write_bytes(result.output)
        if result.output != expected_path.read_bytes():
            raise RuntimeError("relocated output differs from independently assembled expected fixture")

        disassemble(f9dasm, original_path, stage / "original_f9dasm.asm")
        disassemble(f9dasm, relocated_path, stage / "relocated_f9dasm.asm")
        forward = relocator.map_document(result, spec, "forward", source_commit)
        reverse = relocator.map_document(result, spec, "reverse", source_commit)
        json_write(stage / "forward_map.json", forward)
        json_write(stage / "reverse_map.json", reverse)
        json_write(stage / "reference_repairs.json", {"repairs": result.repair_log})
        same_offset_differences = [
            {
                "combined_offset": f"0x{index:04X}",
                "cpu_address": f"0x{0x8000 + index:04X}",
                "input_byte": f"{before:02x}",
                "output_byte": f"{after:02x}",
            }
            for index, (before, after) in enumerate(zip(original, result.output))
            if before != after
        ]
        json_write(
            stage / "differences.json",
            {
                "schema_version": "bpdx.mc6809-relocation-differences.v1",
                "semantic_replacements": [
                    {
                        "id": item.identifier,
                        "original_start": relocator.hex_addr(item.original_start),
                        "original_end_exclusive": relocator.hex_addr(item.original_end),
                        "original_hex": item.original_bytes.hex(),
                        "replacement_hex": item.replacement_bytes.hex(),
                        "size_delta": item.delta,
                    }
                    for item in result.replacements
                ],
                "reference_repairs": result.repair_log,
                "same_offset_difference_count": len(same_offset_differences),
                "same_offset_differences": same_offset_differences,
                "note": "Same-offset differences are diagnostic only after reflow; semantic maps and repair records are authoritative.",
            },
        )
        provenance_path = stage / "byte_provenance.jsonl"
        provenance_path.write_text(
            "".join(
                json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n"
                for record in relocator.provenance_records(result, spec)
            ),
            encoding="utf-8",
        )
        repaired = sum(item["status"] == "repaired" for item in result.repair_log)
        preserved_external = sum(
            item["status"] == "preserved_external" for item in result.repair_log
        )
        already_correct = sum(
            item["status"] == "already_correct" for item in result.repair_log
        )
        vector_entries = [
            item for item in result.repair_log if item["type"] == "vector_table16"
        ]
        report = {
            "schema_version": "bpdx.mc6809-relocation-validation.v1",
            "source_commit": source_commit,
            "tools": {
                "lwasm": lwasm.name,
                "f9dasm": f9dasm.name,
            },
            "input_sha256": sha256(original_path),
            "relocated_sha256": sha256(relocated_path),
            "expected_sha256": sha256(expected_path),
            "relocated_matches_independent_assembly": True,
            "deterministic": True,
            "input_bytes": len(original),
            "output_bytes": len(result.output),
            "shift_table": [
                {"original_address": relocator.hex_addr(address), "delta": delta}
                for address, delta in result.shifts
            ],
            "reference_results": {
                "total_entries": len(result.repair_log),
                "repaired": repaired,
                "already_correct_after_layout": already_correct,
                "preserved_external": preserved_external,
            },
            "fixed_vector_location": "0x80F0-0x80FF",
            "fixed_vector_entries_verified": len(vector_entries),
            "coverage": result.coverage,
        }
        json_write(stage / "validation_report.json", report)
        audit = [
            "Baby Pac-Man DX MC6809 relocation fixture audit",
            f"source commit: {source_commit}",
            f"LWASM input SHA-256: {report['input_sha256']}",
            f"relocated SHA-256: {report['relocated_sha256']}",
            f"independently assembled expected SHA-256: {report['expected_sha256']}",
            "relocated matches independent assembly: yes",
            "deterministic repeated relocation: yes",
            f"input/output bytes accounted: {len(original)}/{len(result.output)}",
            f"reference entries: {len(result.repair_log)}",
            f"repaired: {repaired}",
            f"already correct after equal source/target movement: {already_correct}",
            f"preserved RAM/hardware references: {preserved_external}",
            f"fixed vector entries verified: {len(vector_entries)}",
        ]
        (stage / "audit.txt").write_text("\n".join(audit) + "\n", encoding="utf-8")
        manifest = {
            "schema_version": "bpdx.mc6809-relocation-fixture-manifest.v1",
            "source_commit": source_commit,
            "source": str(source_path.relative_to(ROOT)),
            "expected_source": str(expected_source_path.relative_to(ROOT)),
            "spec": str(spec_path.relative_to(ROOT)),
            "artifacts": {
                path.relative_to(stage).as_posix(): sha256(path)
                for path in sorted(item for item in stage.rglob("*") if item.is_file())
            },
        }
        json_write(stage / "manifest.json", manifest)
        destination = args.output.resolve()
        if destination.exists():
            shutil.rmtree(destination)
        os.replace(stage, destination)
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise

    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
