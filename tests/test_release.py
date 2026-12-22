import hashlib
import json
from pathlib import Path
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BUILD = "dx-build-14_2026-12-20_1450"
ZIP = ROOT / "Releases/BabyPacManDX-v1.0.zip"


class ReleaseZipTests(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((ROOT / "patches" / BUILD / "manifest.json").read_text())
        self.package = zipfile.ZipFile(ZIP)
        self.addCleanup(self.package.close)

    def test_holds_only_text_and_the_release_patches(self):
        names = sorted(Path(name).name for name in self.package.namelist())
        expected = sorted(["README.txt", "CHECKSUMS.txt"] + [item["patch"] for item in self.manifest["patched"]])
        self.assertEqual(names, expected)
        for item in self.manifest["patched"]:
            data = self.package.read(f"BabyPacManDX-v1.0/patches/{item['patch']}")
            self.assertEqual(data, (ROOT / "patches" / BUILD / item["patch"]).read_bytes())
            self.assertEqual(data[:4], b"BPS1")

    def test_checksums_list_every_manifest_hash(self):
        text = self.package.read("BabyPacManDX-v1.0/CHECKSUMS.txt").decode()
        self.assertEqual(text.replace("\r\n", "\n"), (ROOT / "Releases/CHECKSUMS.txt").read_text())
        for item in self.manifest["original_set"]:
            self.assertIn(item["sha256"], text)
        for item in self.manifest["patched"]:
            for key in ("original_sha256", "patch_sha256", "patched_sha256"):
                self.assertIn(item[key], text)

    def test_sha256_file_matches_the_zip(self):
        recorded = (ROOT / "Releases/BabyPacManDX-v1.0.zip.sha256").read_text().split()[0]
        self.assertEqual(recorded, hashlib.sha256(ZIP.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
