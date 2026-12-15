#!/usr/bin/env python3
from __future__ import annotations

import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/semantic"))
import mc6809_relocator as relocator  # noqa: E402


class MC6809RelocatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        candidates = sorted((ROOT / ".tools").glob("lwtools-*/bin/lwasm"))
        command = str(candidates[0]) if candidates else shutil.which("lwasm")
        if not command:
            raise unittest.SkipTest("LWASM is required for the executable relocation fixture")
        cls.temp = tempfile.TemporaryDirectory()
        temp_root = Path(cls.temp.name)
        fixture_root = ROOT / "tests/fixtures/semantic"
        cls.original_path = temp_root / "original.bin"
        cls.expected_path = temp_root / "expected.bin"
        for source, output in (
            (fixture_root / "mc6809_relocation_fixture.asm", cls.original_path),
            (fixture_root / "mc6809_relocation_expected.asm", cls.expected_path),
        ):
            subprocess.run(
                [command, "--6809", "--format=raw", f"--output={output}", str(source)],
                cwd=ROOT,
                check=True,
                capture_output=True,
                text=True,
            )
        cls.original = cls.original_path.read_bytes()
        cls.expected = cls.expected_path.read_bytes()
        cls.spec = json.loads(
            (fixture_root / "mc6809_relocation_fixture.json").read_text(encoding="utf-8")
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def test_native_relocation_matches_independent_lwasm_layout(self) -> None:
        result = relocator.relocate_image(self.original, self.spec)
        self.assertEqual(result.output, self.expected)
        self.assertEqual(result.shifts, [(0x8018, 2), (0x80E0, -2)])
        self.assertEqual(result.coverage["input_accounted_bytes"], 256)
        self.assertEqual(result.coverage["output_accounted_bytes"], 256)
        statuses = [entry["status"] for entry in result.repair_log]
        self.assertEqual(statuses.count("repaired"), 15)
        self.assertEqual(statuses.count("already_correct"), 4)
        self.assertEqual(statuses.count("preserved_external"), 2)
        self.assertEqual(result.output[0xF0:0x100], self.expected[0xF0:0x100])
        self.assertEqual(result.output[0x12:0x18], bytes.fromhex("be6000b64000"))

    def test_maps_and_provenance_account_for_variable_ranges(self) -> None:
        result = relocator.relocate_image(self.original, self.spec)
        forward = relocator.map_document(result, self.spec, "forward", "fixture")
        reverse = relocator.map_document(result, self.spec, "reverse", "fixture")
        self.assertEqual(forward["coverage"]["input_accounted_bytes"], 256)
        self.assertEqual(reverse["coverage"]["output_accounted_bytes"], 256)
        expanded = next(
            item for item in forward["mappings"]
            if item["mapping_id"] == "replacement:expand-one-to-three"
        )
        contracted = next(
            item for item in forward["mappings"]
            if item["mapping_id"] == "replacement:contract-three-to-one"
        )
        self.assertEqual(expanded["cardinality"], "one_to_many")
        self.assertEqual(contracted["cardinality"], "many_to_one")
        records = list(relocator.provenance_records(result, self.spec))
        self.assertEqual(len(records), 256)
        self.assertEqual(records[-1]["destination_cpu_address"], "0x80FF")

    def test_incomplete_inventory_and_fixed_vector_movement_fail(self) -> None:
        incomplete = copy.deepcopy(self.spec)
        incomplete["image"]["reference_inventory_complete"] = False
        with self.assertRaisesRegex(relocator.RelocationError, "complete reference inventory"):
            relocator.relocate_image(self.original, incomplete)

        moving_vectors = copy.deepcopy(self.spec)
        moving_vectors["replacements"] = moving_vectors["replacements"][:1]
        moving_vectors["image"]["fixed_output_size"] = False
        with self.assertRaisesRegex(relocator.RelocationError, "fixed range.*would move"):
            relocator.relocate_image(self.original, moving_vectors)

    def test_branch_overflow_and_byte_precondition_fail(self) -> None:
        overflow = copy.deepcopy(self.spec)
        overflow["fixed_ranges"] = []
        overflow["image"]["fixed_output_size"] = False
        overflow["replacements"] = overflow["replacements"][:1]
        overflow["replacements"][0]["replacement_hex"] = "12" * 200
        with self.assertRaisesRegex(relocator.RelocationError, "8-bit displacement overflow"):
            relocator.relocate_image(self.original, overflow)

        wrong = copy.deepcopy(self.spec)
        wrong["replacements"][0]["expected_hex"] = "00"
        with self.assertRaisesRegex(relocator.RelocationError, "precondition failed"):
            relocator.relocate_image(self.original, wrong)

    def test_bounded_block_reorder_preserves_bytes_and_translates_interiors(self) -> None:
        image = bytes(range(32))
        blocks = [
            {
                "id": "first",
                "original_start": "0x8008",
                "original_end_exclusive": "0x800D",
                "destination_start": "0x800B",
                "expected_hex": image[8:13].hex(),
                "semantic_symbol": "FIRST",
                "feature_id": "fixture",
                "rationale": "fixture first block",
            },
            {
                "id": "second",
                "original_start": "0x800D",
                "original_end_exclusive": "0x8010",
                "destination_start": "0x8008",
                "expected_hex": image[13:16].hex(),
                "semantic_symbol": "SECOND",
                "feature_id": "fixture",
                "rationale": "fixture second block",
            },
        ]
        result = relocator.reorder_blocks(image, 0x8000, blocks)
        self.assertEqual(result.output[:8], image[:8])
        self.assertEqual(result.output[8:16], image[13:16] + image[8:13])
        self.assertEqual(result.output[16:], image[16:])
        self.assertEqual(relocator.translate_reordered_address(0x8009, result.blocks), 0x800C)
        self.assertEqual(relocator.translate_reordered_address(0x800E, result.blocks), 0x8009)
        self.assertEqual(relocator.translate_reordered_address(0x8010, result.blocks), 0x8010)
        self.assertEqual(result.coverage["input_accounted_bytes"], 32)
        self.assertEqual(result.coverage["output_accounted_bytes"], 32)

    def test_bounded_block_reorder_rejects_bad_layout_and_bytes(self) -> None:
        image = bytes(range(32))
        valid = [
            {
                "id": "a", "original_start": "0x8008",
                "original_end_exclusive": "0x800C", "destination_start": "0x800C",
                "expected_hex": image[8:12].hex(), "semantic_symbol": "A",
                "feature_id": "fixture", "rationale": "fixture",
            },
            {
                "id": "b", "original_start": "0x800C",
                "original_end_exclusive": "0x8010", "destination_start": "0x8008",
                "expected_hex": image[12:16].hex(), "semantic_symbol": "B",
                "feature_id": "fixture", "rationale": "fixture",
            },
        ]
        wrong_bytes = copy.deepcopy(valid)
        wrong_bytes[0]["expected_hex"] = "00" * 4
        with self.assertRaisesRegex(relocator.RelocationError, "precondition failed"):
            relocator.reorder_blocks(image, 0x8000, wrong_bytes)

        gap = copy.deepcopy(valid)
        gap[1]["destination_start"] = "0x8007"
        with self.assertRaisesRegex(relocator.RelocationError, "gap|differ"):
            relocator.reorder_blocks(image, 0x8000, gap)

        overlap = copy.deepcopy(valid)
        overlap[1]["original_start"] = "0x800B"
        overlap[1]["expected_hex"] = image[11:16].hex()
        with self.assertRaisesRegex(relocator.RelocationError, "overlap"):
            relocator.reorder_blocks(image, 0x8000, overlap)


if __name__ == "__main__":
    unittest.main()
