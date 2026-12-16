#!/usr/bin/env python3
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/semantic"))
import build_variable_relocation as builder  # noqa: E402
import mc6809_relocator as relocator  # noqa: E402
import reference_discovery as discovery  # noqa: E402
from mc6809_decoder import DecodeError, decode  # noqa: E402

ARCHIVE = ROOT / "roms/babypac.zip"
XREFS = ROOT / "artifacts/ghidra/vidiot-set1/xrefs.tsv"


def one(text: str, address: int = 0x8000):
    return decode(bytes.fromhex(text), address, address)


class DecoderTests(unittest.TestCase):
    def test_lengths_cycles_and_targets(self) -> None:
        # Cycle values are from the MC6809 datasheet instruction and indexed-mode tables.
        for text, size, cycles, target in (
            ("A642", 2, 5, None), ("A6C802", 3, 5, None), ("A6C90090", 4, 8, None),
            ("AD96", 2, 11, None), ("2051", 2, 3, 0x8053), ("10270010", 4, 5, 0x8014),
            ("BD8426", 3, 8, 0x8426), ("7E813E", 3, 4, 0x813E), ("8E835F", 3, 3, 0x835F),
            ("3406", 2, 7, None), ("39", 1, 5, None), ("6E9FFFFE", 4, 8, 0xFFFE),
            ("308D0010", 4, 9, 0x8014), ("8D39", 2, 7, 0x803B), ("12", 1, 2, None),
        ):
            with self.subTest(text):
                item = one(text)
                self.assertEqual((item.size, item.cycles, item.target), (size, cycles, target))

    def test_undefined_encodings_are_rejected(self) -> None:
        for text in ("01", "1FBF", "A687", "A690", "1012"):
            with self.subTest(text), self.assertRaises(DecodeError):
                one(text)


class ReplacementRelocationTests(unittest.TestCase):
    """Synthetic image: NOP..., LDA 2,U at $8004, data, LDA #1/RTS at $800C, tail at $8014."""

    def setUp(self) -> None:
        self.image = bytearray(b"\x12" * 32)
        self.image[4:6] = bytes.fromhex("A642")
        self.image[0x0C:0x0F] = bytes.fromhex("860139")
        self.image[0x14:0x17] = bytes.fromhex("860139")
        common = {"semantic_symbol": "T", "feature_id": "fixture", "rationale": "fixture"}
        self.spec = {
            "schema_version": relocator.SCHEMA_VERSION,
            "image": {"cpu_start": "0x8000", "cpu_end_exclusive": "0x8020",
                      "sha256": relocator.sha256_bytes(bytes(self.image)),
                      "fixed_output_size": True, "reference_inventory_complete": True,
                      "reference_inventory_evidence": ["authored fixture"]},
            "replacements": [
                {"id": "grow", "original_start": "0x8004", "original_end_exclusive": "0x8006",
                 "expected_hex": "A642", "replacement_hex": "A6C802", **common},
                {"id": "shrink", "original_start": "0x800C", "original_end_exclusive": "0x800F",
                 "expected_hex": "860139", "replacement_hex": "2000", **common,
                 "relocations": [{"type": "branch8", "operand_offset": 1, "target": "0x8014"}]}],
            "fixed_ranges": [{"start": "0x800F", "end_exclusive": "0x8020"}], "references": [],
        }

    def relocate(self, spec):
        return relocator.relocate_image(bytes(self.image), spec)

    def test_replacement_reference_uses_final_layout(self) -> None:
        result = self.relocate(self.spec)
        self.assertEqual(result.output[4:7], bytes.fromhex("A6C802"))
        branch = decode(result.output, 0x8000, 0x800D)
        self.assertEqual((branch.mnemonic, branch.target), ("BRA", 0x8014))
        self.assertEqual(len(result.output), 32)

    def test_bad_replacement_references_fail(self) -> None:
        changes = {
            "placeholder is not zero": lambda s: s["replacements"][1].update(replacement_hex="2005"),
            "interior": lambda s: s["replacements"][1]["relocations"][0].update(target="0x8005"),
            "operand is outside": lambda s: s["replacements"][1]["relocations"][0].update(operand_offset=2),
            "unsupported type": lambda s: s["replacements"][1]["relocations"][0].update(type="guess"),
        }
        for message, change in changes.items():
            spec = copy.deepcopy(self.spec)
            change(spec)
            with self.subTest(message), self.assertRaisesRegex(relocator.RelocationError, message):
                self.relocate(spec)

    def test_reference_into_replaced_instruction_fails(self) -> None:
        self.image[0:2] = bytes.fromhex("2003")  # BRA $8005, inside the replaced LDA
        self.spec["image"]["sha256"] = relocator.sha256_bytes(bytes(self.image))
        self.spec["references"] = [{"id": "r", "type": "branch8", "source": "0x8000",
                                    "target": "0x8005", "expected_hex": "2003"}]
        with self.assertRaisesRegex(relocator.RelocationError, "interior"):
            self.relocate(self.spec)


class DiscoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.base = 0xFF00
        self.image = bytearray(256)
        # LDX #table; LDA ,X; JSR [A,X]; BRA self -- one handler at $FF18 (RTS).
        self.image[0:9] = bytes.fromhex("8EFF10A684AD9620FE")
        self.image[0x10:0x12] = bytes.fromhex("FF18")
        self.image[0x18] = 0x39
        for address in range(0xF0, 0x100, 2):
            self.image[address:address + 2] = bytes.fromhex("FF00")
        self.tables = [{"id": "t", "start": "0xFF10", "entry_count": 1, "dispatch_site": "0xFF05",
                        "dispatch_hex": "AD96", "base_loader": "0xFF00", "base_loader_hex": "8EFF10"}]

    def run_discovery(self, reviewed=()):
        image = bytes(self.image)
        tables = discovery.load_tables(image, self.base, self.tables)
        found = discovery.traverse(image, self.base, tables)
        return discovery.discover(image, self.base, (0xFF10, 0xFF21), found, tables, list(reviewed))

    def test_table_pointer_and_loader_are_found(self) -> None:
        references, report = self.run_discovery()
        self.assertEqual([item["type"] for item in references], ["absolute16", "dispatch_table16"])
        self.assertEqual(report["summary"]["raw_word_candidates"], 2)

    def test_unexplained_candidates_and_stale_reviews_fail(self) -> None:
        self.image[0x40:0x42] = bytes.fromhex("FF12")
        with self.assertRaisesRegex(discovery.DiscoveryError, "unexplained word16"):
            self.run_discovery()
        record = {"address": "0xFF40", "kind": "word16", "apparent_target": "0xFF12", "evidence": "x"}
        _, report = self.run_discovery([record])
        self.assertEqual(report["summary"]["raw_reviewed_non_references"], 1)
        self.image[0x40:0x42] = b"\0\0"
        with self.assertRaisesRegex(discovery.DiscoveryError, "stale"):
            self.run_discovery([record])
        self.image[0x30:0x32] = bytes.fromhex("20E0")  # a possible BRA $FF12 in unclassified bytes
        with self.assertRaisesRegex(discovery.DiscoveryError, "unexplained branch8"):
            self.run_discovery()

    def test_undeclared_computed_transfer_fails(self) -> None:
        self.image[0x18:0x1A] = bytes.fromhex("6E84")
        with self.assertRaisesRegex(discovery.DiscoveryError, "undeclared computed transfer"):
            self.run_discovery()


class PublishTests(unittest.TestCase):
    def test_existing_build_is_never_replaced(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            stage, output = Path(root, "stage"), Path(root, "output")
            for path, text in ((stage, "new"), (output, "old")):
                path.mkdir()
                path.joinpath("file").write_text(text, encoding="utf-8")
            with self.assertRaisesRegex(builder.VariableRelocationError, "different content"):
                builder.publish(stage, output)
            self.assertEqual(output.joinpath("file").read_text(encoding="utf-8"), "old")


@unittest.skipUnless(ARCHIVE.is_file() and XREFS.is_file(), "owner ROM and Ghidra export required")
class OriginalROMTests(unittest.TestCase):
    def build(self, change=None):
        spec = json.loads(builder.DEFAULT_SPEC.read_text(encoding="utf-8"))
        if change:
            change(spec)
        with tempfile.TemporaryDirectory() as root:
            path = Path(root, "spec.json")
            path.write_text(json.dumps(spec), encoding="utf-8")
            return builder.build(builder.DEFAULT_SEMANTIC_SPEC, path, ARCHIVE, Path(root, "out"))

    def test_expected_image_and_accounting(self) -> None:
        result = self.build()
        self.assertEqual(result["build"]["output_sha256"],
                         "da385ba11c6a085311de3b7d0ec6fa0f0a31e87d90831fad01fb5716b9aa0b7e")
        self.assertEqual([item["socket"] for item in result["members"] if not item["byte_identical"]],
                         ["U9"])
        self.assertTrue(all(item["additive_checksum"] == "0xFF" for item in result["members"]))

    def test_non_equivalent_replacements_fail(self) -> None:
        def wrong_offset(spec):
            spec["replacements"][0]["replacement_hex"] = "A6C803"

        def wrong_tail(spec):
            spec["replacements"][1]["tail_start"] = "0x8478"
            spec["replacements"][1]["relocations"][0]["target"] = "0x8478"

        for change in (wrong_offset, wrong_tail):
            with self.subTest(change.__name__), self.assertRaises(builder.VariableRelocationError):
                self.build(change)

    def test_missing_dispatch_table_evidence_fails(self) -> None:
        with self.assertRaisesRegex(discovery.DiscoveryError, "undeclared computed transfer"):
            self.build(lambda spec: spec["dispatch_tables"].pop())


if __name__ == "__main__":
    unittest.main()
