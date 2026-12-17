import json
from pathlib import Path
import random
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools/patches"), str(ROOT / "patches")]
import apply_patch  # noqa: E402
import bps  # noqa: E402

ARCHIVE = ROOT / "roms/babypac.zip"


class FormatTests(unittest.TestCase):
    def test_round_trips(self):
        rng = random.Random(7)
        for case in range(200):
            source = bytes(rng.randrange(256) for _ in range(rng.randrange(1, 400)))
            target = bytearray(source)
            for _ in range(rng.randrange(0, 8)):
                at = rng.randrange(len(target))
                target[at:at + 5] = bytes(rng.randrange(256) for _ in range(5))
            if case % 3 == 0:
                target = target[1:] + target[:1]
            target = bytes(target[:len(source)]).ljust(len(source), b"\0")
            self.assertEqual(apply_patch.bps_apply(source, bps.create(source, target, b"m" * (case % 3))), target)

    def test_wrong_source_and_damage_are_refused(self):
        patch = bps.create(b"abcdefgh", b"abcXefgh")
        with self.assertRaises(apply_patch.PatchError):
            apply_patch.bps_apply(b"abcdefgX", patch)
        with self.assertRaises(apply_patch.PatchError):
            apply_patch.bps_apply(b"abcdefgh", patch[:-1] + bytes([patch[-1] ^ 1]))

    def test_only_vidiot_members_change(self):
        for path in (ROOT / "patches").glob("*/manifest.json"):
            manifest = json.loads(path.read_text())
            self.assertTrue(all(item["socket"].startswith("Vidiot U") and item["socket"] != "Vidiot U29"
                                for item in manifest["patched"]), path)


@unittest.skipUnless(ARCHIVE.exists(), "owner-supplied ROMs are absent")
class ArchiveTests(unittest.TestCase):
    def test_every_build_applies_and_matches_its_manifest(self):
        before = ARCHIVE.read_bytes()
        for path in sorted((ROOT / "patches").glob("*/manifest.json")):
            manifest = json.loads(path.read_text())
            with tempfile.TemporaryDirectory() as directory:
                out = Path(directory) / "out"
                apply_patch.build(path.parent.name, ARCHIVE, out)
                with zipfile.ZipFile(out / "babypac.zip") as package:
                    files = {name: package.read(name) for name in package.namelist()}
                for item in manifest["patched"]:
                    self.assertEqual(apply_patch.sha256(files[item["filename"]]), item["patched_sha256"])
                for item in manifest["original_set"]:
                    if item["filename"] in manifest["unchanged"]:
                        self.assertEqual(apply_patch.sha256(files[item["filename"]]), item["sha256"])
                with self.assertRaises(apply_patch.PatchError):
                    apply_patch.build(path.parent.name, ARCHIVE, out)  # never overwrites
        self.assertEqual(ARCHIVE.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
