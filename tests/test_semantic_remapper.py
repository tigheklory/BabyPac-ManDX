#!/usr/bin/env python3
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/semantic"))
import rom_remapper as remap  # noqa: E402


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class SemanticRemapperTests(unittest.TestCase):
    def make_fixture(self, root: Path) -> tuple[Path, Path, dict, bytes]:
        chunks = [bytes(range(index * 4, index * 4 + 4)) for index in range(4)]
        names = ["u9.fixture", "u10.fixture", "u11.fixture", "u12.fixture"]
        archive = root / "fixture.zip"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED) as output:
            for name, data in zip(names, chunks):
                output.writestr(name, data)
        combined = b"".join(chunks)
        members = []
        for index, (name, data) in enumerate(zip(names, chunks)):
            start = 0x8000 + index * 4
            members.append(
                {
                    "socket": f"U{9 + index}",
                    "filename": name,
                    "cpu_start": hex(start),
                    "cpu_end_exclusive": hex(start + 4),
                    "image_offset": hex(index * 4),
                    "size": 4,
                    "sha256": digest(data),
                    "semantic_symbol": f"FIXTURE_U{9 + index}",
                }
            )
        spec = {
            "schema_version": remap.SPEC_SCHEMA,
            "spec_id": "test-fixture",
            "identity": {
                "rom_revision": "fixture",
                "mame_set": "fixture",
                "cpu": "vidiot_mc6809",
                "address_space": "program",
                "cpu_start": "0x8000",
                "cpu_end_exclusive": "0x8010",
                "archive": {"filename": archive.name, "sha256": digest(archive.read_bytes())},
                "combined_image": {"filename": "video_8000.bin", "size": 16, "sha256": digest(combined)},
            },
            "members": members,
            "profiles": {
                "stock": {"inherits": None, "description": "fixture", "features": ["stock_baseline"], "planned_features": [], "replacements": []},
                "classic_plus": {"inherits": "stock", "description": "fixture", "features": [], "planned_features": [], "replacements": []},
                "dx": {"inherits": "classic_plus", "description": "fixture", "features": [], "planned_features": [], "replacements": []},
            },
            "classifications": sorted(remap.CLASSIFICATIONS),
            "relocation": {"schema_reserved": True, "implemented": False, "engine_available": True, "production_enabled": False, "policy": "fixture"},
        }
        spec_path = root / "fixture.json"
        spec_path.write_text(json.dumps(spec), encoding="utf-8")
        return spec_path, archive, spec, combined

    @staticmethod
    def replacement(identifier: str, start: int, expected: bytes, new: bytes) -> dict:
        return {
            "id": identifier,
            "semantic_symbol": identifier.upper().replace("-", "_"),
            "classification": "modified",
            "feature_id": "fixture_feature",
            "rationale": "Exercise evidence-checked fixed-size replacement support.",
            "original": {"cpu": "vidiot_mc6809", "address_space": "program", "start": hex(start), "end_exclusive": hex(start + len(expected))},
            "destination": {"cpu": "vidiot_mc6809", "address_space": "program", "start": hex(start), "end_exclusive": hex(start + len(expected))},
            "expected_hex": expected.hex(),
            "source": {"kind": "inline_hex", "hex": new.hex()},
        }

    def test_noop_profiles_split_and_build_deterministically(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            spec_path, archive, _, combined = self.make_fixture(root)
            first = root / "first"
            second = root / "second"
            for profile in ("stock", "classic_plus", "dx"):
                result = remap.build_profile(spec_path, archive, first, profile, "fixture-commit")
                remap.build_profile(spec_path, archive, second, profile, "fixture-commit")
                self.assertTrue(result["byte_identical"])
                self.assertEqual((first / profile / "video_8000.bin").read_bytes(), combined)
                self.assertEqual(remap._tree_bytes(first / profile), remap._tree_bytes(second / profile))
                self.assertEqual(len(list((first / profile / "roms").iterdir())), 4)
                manifest = json.loads((first / profile / "manifest.json").read_text())
                self.assertEqual(manifest["coverage"]["input_accounted_bytes"], 16)
                self.assertEqual(manifest["coverage"]["output_accounted_bytes"], 16)

    def test_fixed_replacement_is_checked_mapped_and_audited(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            spec_path, archive, spec, combined = self.make_fixture(root)
            spec["profiles"]["classic_plus"]["replacements"] = [
                self.replacement("fixture-byte-change", 0x8005, combined[5:6], b"\xA5")
            ]
            spec_path.write_text(json.dumps(spec), encoding="utf-8")
            result = remap.build_profile(spec_path, archive, root / "out", "classic_plus", "fixture-commit")
            self.assertFalse(result["byte_identical"])
            self.assertEqual(result["changed_bytes"], 1)
            output = (root / "out/classic_plus/video_8000.bin").read_bytes()
            self.assertEqual(output[5], 0xA5)
            differences = json.loads((root / "out/classic_plus/differences.json").read_text())
            self.assertEqual(differences["ranges"][0]["classification"], "modified")
            forward = json.loads((root / "out/classic_plus/forward_map.json").read_text())
            mapped = remap.lookup_address(forward, "forward", 0x8005)
            self.assertEqual(mapped["hits"][0]["mapped_address"], "0x8005")
            self.assertEqual(mapped["hits"][0]["classification"], "modified")

    def test_fail_closed_conditions(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            spec_path, archive, spec, combined = self.make_fixture(root)

            wrong = self.replacement("wrong", 0x8001, b"\xFF", b"\x10")
            with self.assertRaisesRegex(remap.SemanticBuildError, "precondition"):
                remap.apply_replacements(spec, spec_path, combined, [wrong])

            one = self.replacement("one", 0x8001, combined[1:3], b"\xA1\xA2")
            two = self.replacement("two", 0x8002, combined[2:4], b"\xB2\xB3")
            with self.assertRaisesRegex(remap.SemanticBuildError, "overlaps"):
                remap.apply_replacements(spec, spec_path, combined, [one, two])

            outside = self.replacement("outside", 0x8010, b"\x00", b"\x01")
            with self.assertRaisesRegex(remap.SemanticBuildError, "outside"):
                remap.apply_replacements(spec, spec_path, combined, [outside])

            destination_outside = self.replacement("destination-outside", 0x8001, combined[1:2], b"\x01")
            destination_outside["destination"]["start"] = "0x8010"
            destination_outside["destination"]["end_exclusive"] = "0x8011"
            with self.assertRaisesRegex(remap.SemanticBuildError, "destination is outside"):
                remap.apply_replacements(spec, spec_path, combined, [destination_outside])

            moved = self.replacement("moved", 0x8001, combined[1:2], b"\x01")
            moved["destination"]["start"] = "0x8002"
            moved["destination"]["end_exclusive"] = "0x8003"
            with self.assertRaisesRegex(remap.SemanticBuildError, "unresolved relocation"):
                remap.apply_replacements(spec, spec_path, combined, [moved])

            bad_hash_spec = copy.deepcopy(spec)
            bad_hash_spec["identity"]["archive"]["sha256"] = "0" * 64
            with self.assertRaisesRegex(remap.SemanticBuildError, "incompatible ROM archive"):
                remap.load_archive(bad_hash_spec, archive)

            mappings = remap.create_mappings(spec, "stock", [])
            altered = bytearray(combined)
            altered[0] ^= 0xFF
            with self.assertRaisesRegex(remap.SemanticBuildError, "unaccounted output difference"):
                remap.audit_images(spec, combined, bytes(altered), mappings, [])

    def test_lookup_boundaries_new_removed_and_ambiguous(self) -> None:
        fixture = json.loads((ROOT / "tests/fixtures/semantic/lookup_map.json").read_text())
        start = remap.lookup_address(fixture, "forward", 0x1000)
        interior = remap.lookup_address(fixture, "forward", 0x1002)
        last = remap.lookup_address(fixture, "forward", 0x1003)
        boundary = remap.lookup_address(fixture, "forward", 0x1004)
        self.assertEqual(start["hits"][0]["mapped_address"], "0x2000")
        self.assertEqual(interior["hits"][0]["mapped_address"], "0x2002")
        self.assertEqual(last["hits"][0]["mapped_address"], "0x2003")
        self.assertEqual(boundary["hits"][0]["mapping_id"], "relocated")

        removed = remap.lookup_address(fixture, "forward", 0x1008)
        self.assertEqual(removed["hits"][0]["status"], "removed")
        added = remap.lookup_address(fixture, "reverse", 0x4001)
        self.assertEqual(added["hits"][0]["status"], "added")
        duplicated = remap.lookup_address(fixture, "forward", 0x100A)
        self.assertTrue(duplicated["ambiguous"])
        self.assertEqual({hit["mapped_address"] for hit in duplicated["hits"]}, {"0x5000", "0x6000"})
        merged = remap.lookup_address(fixture, "reverse", 0x7001)
        self.assertTrue(merged["ambiguous"])
        self.assertEqual({hit["mapped_address"] for hit in merged["hits"]}, {"0x100D", "0x1011"})
        end_exclusive = remap.lookup_address(fixture, "forward", 0x1016)
        self.assertEqual(end_exclusive["hit_count"], 0)
        self.assertEqual({item["classification"] for item in fixture["mappings"]}, remap.CLASSIFICATIONS)


if __name__ == "__main__":
    unittest.main()
