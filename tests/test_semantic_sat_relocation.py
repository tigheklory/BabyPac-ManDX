#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/semantic"))
import build_sat_accessor_relocation as experiment  # noqa: E402
import mc6809_relocator as relocator  # noqa: E402


class SATRelocationDiscoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.image = bytearray(32)
        self.image[0:3] = bytes.fromhex("BD8011")
        self.image[4:6] = bytes.fromhex("8010")
        self.block = relocator.BlockMove(
            identifier="moved",
            original_start=0x8010,
            original_end=0x8014,
            destination_start=0x8010,
            original_bytes=b"\0\0\0\0",
            semantic_symbol="MOVED",
            feature_id="fixture",
            rationale="fixture",
        )
        self.xrefs = [
            {
                "source_function": "8000", "from": "8000",
                "type": "UNCONDITIONAL_CALL", "to": "8011",
                "target_function": "8010", "target_symbol": "MOVED",
                "source_address": 0x8000, "target_address": 0x8011,
            },
            {
                "source_function": "NONE", "from": "8004",
                "type": "DATA", "to": "8010", "target_function": "8010",
                "target_symbol": "MOVED", "source_address": 0x8004,
                "target_address": 0x8010,
            },
        ]

    def test_matches_instruction_pointer_and_interior_target(self) -> None:
        found, summary = experiment._discover_references(
            bytes(self.image), 0x8000, [self.block], self.xrefs, {0xBD: "JSR extended"}
        )
        self.assertEqual([item["kind"] for item in found], ["instruction", "pointer"])
        self.assertEqual(summary["matched_references"], 2)
        self.assertEqual(summary["pointer_references"], 1)
        self.assertEqual(summary["interior_targets"], 1)

    def test_rejects_unmatched_and_computed_references(self) -> None:
        with self.assertRaisesRegex(experiment.ExperimentError, "matching Ghidra"):
            experiment._discover_references(
                bytes(self.image), 0x8000, [self.block], self.xrefs[:1],
                {0xBD: "JSR extended"},
            )
        computed = [dict(self.xrefs[0], type="COMPUTED_CALL")]
        with self.assertRaisesRegex(experiment.ExperimentError, "computed"):
            experiment._discover_references(
                bytes(self.image), 0x8000, [self.block], computed,
                {0xBD: "JSR extended"},
            )


if __name__ == "__main__":
    unittest.main()
