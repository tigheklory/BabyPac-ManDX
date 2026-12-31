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
        for item in self.manifest["original_set"]:
            self.assertIn(item["sha256"], text)
        for item in self.manifest["patched"]:
            for key in ("original_sha256", "patch_sha256", "patched_sha256"):
                self.assertIn(item[key], text)

    def test_sha256_file_matches_the_zip(self):
        recorded = (ROOT / "Releases/BabyPacManDX-v1.0.zip.sha256").read_text().split()[0]
        self.assertEqual(recorded, hashlib.sha256(ZIP.read_bytes()).hexdigest())


class Release11Tests(unittest.TestCase):
    """DX 1.1: two versions, each in its own patches/ folder (Releases/README.md)."""
    VERSIONS = {"menu": "dx-font-build-07_2026-12-30_1007", "stealth": "dx-font-build-08_2026-12-30_1007"}
    ZIP = ROOT / "Releases/BabyPacManDX-v1.1.zip"

    def setUp(self):
        self.package = zipfile.ZipFile(self.ZIP)
        self.addCleanup(self.package.close)
        self.manifests = {v: json.loads((ROOT / "patches" / b / "manifest.json").read_text())
                          for v, b in self.VERSIONS.items()}

    def test_holds_only_text_and_both_versions_patches(self):
        expected = ["BabyPacManDX-v1.1/README.txt", "BabyPacManDX-v1.1/CHECKSUMS.txt"]
        for version, manifest in self.manifests.items():
            self.assertEqual(sorted(i["socket"] for i in manifest["patched"]),
                             ["Vidiot U10", "Vidiot U11", "Vidiot U12", "Vidiot U9"])
            for item in manifest["patched"]:
                name = f"BabyPacManDX-v1.1/patches/{version}/{item['patch']}"
                expected.append(name)
                data = self.package.read(name)
                self.assertEqual(data, (ROOT / "patches" / self.VERSIONS[version] / item["patch"]).read_bytes())
                self.assertEqual(data[:4], b"BPS1")
        self.assertEqual(sorted(self.package.namelist()), sorted(expected))

    def test_checksums_list_every_manifest_hash(self):
        text = self.package.read("BabyPacManDX-v1.1/CHECKSUMS.txt").decode()
        for manifest in self.manifests.values():
            for item in manifest["original_set"]:
                self.assertIn(item["sha256"], text)
            for item in manifest["patched"]:
                for key in ("original_sha256", "patch_sha256", "patched_sha256"):
                    self.assertIn(item[key], text)

    def test_readme_is_the_1_1_readme(self):
        readme = self.package.read("BabyPacManDX-v1.1/README.txt").decode()
        self.assertTrue(readme.startswith("# Baby Pac-Man DX 1.1"))
        self.assertNotIn("## Download", readme)

    def test_sha256_file_matches_the_zip(self):
        recorded = (ROOT / "Releases/BabyPacManDX-v1.1.zip.sha256").read_text().split()[0]
        self.assertEqual(recorded, hashlib.sha256(self.ZIP.read_bytes()).hexdigest())


class Release12Tests(Release11Tests):
    """DX 1.2: Menu (the same build as DX 1.1) and the new Stealth version, plus the release notes."""
    VERSIONS = {"menu": "dx-font-build-07_2026-12-30_1007", "stealth": "dx-font-build-10_2026-12-30_1237"}
    ZIP = ROOT / "Releases/BabyPacManDX-v1.2.zip"
    NAME = "BabyPacManDX-v1.2"
    TITLE = "# Baby Pac-Man DX 1.2"
    HEADINGS = ("## DX 1.2", "## DX 1.1", "## DX 1.0")
    CURRENT = False  # DX 1.3 replaced it as the current release (Release13Tests)

    def test_holds_only_text_and_both_versions_patches(self):
        expected = [f"{self.NAME}/README.txt", f"{self.NAME}/CHECKSUMS.txt", f"{self.NAME}/RELEASE_NOTES.txt"]
        for version, manifest in self.manifests.items():
            for item in manifest["patched"]:
                name = f"{self.NAME}/patches/{version}/{item['patch']}"
                expected.append(name)
                self.assertEqual(self.package.read(name),
                                 (ROOT / "patches" / self.VERSIONS[version] / item["patch"]).read_bytes())
        self.assertEqual(sorted(self.package.namelist()), sorted(expected))

    def test_checksums_list_every_manifest_hash(self):
        text = self.package.read(f"{self.NAME}/CHECKSUMS.txt").decode()
        if self.CURRENT:  # Releases/CHECKSUMS.txt is the current release's
            self.assertEqual(text.replace("\r\n", "\n"), (ROOT / "Releases/CHECKSUMS.txt").read_text())
        for manifest in self.manifests.values():
            for item in manifest["patched"]:
                for key in ("original_sha256", "patch_sha256", "patched_sha256"):
                    self.assertIn(item[key], text)

    def test_readme_is_the_1_2_readme(self):
        readme = self.package.read(f"{self.NAME}/README.txt").decode().replace("\r\n", "\n")
        self.assertTrue(readme.startswith(self.TITLE))
        self.assertNotIn("## Download", readme)
        self.assertIn("Up, Up, Down, Down, Left, Right, Left, Right", readme)
        self.assertIn("updated arcade-style font", readme)
        notes = self.package.read(f"{self.NAME}/RELEASE_NOTES.txt").decode().replace("\r\n", "\n")
        for heading in self.HEADINGS:
            self.assertIn(heading, notes)
        self.assertNotIn("](", notes)
        if not self.CURRENT:  # patches/README.md describes the current release
            return
        patches_readme = (ROOT / "patches/README.md").read_text()
        for build in self.VERSIONS.values():
            self.assertIn(build, patches_readme)
        for manifest in self.manifests.values():
            for item in manifest["patched"]:
                self.assertIn(item["patched_sha256"], patches_readme)

    def test_readme_is_the_1_1_readme(self):
        pass

    def test_sha256_file_matches_the_zip(self):
        recorded = (ROOT / f"Releases/{self.NAME}.zip.sha256").read_text().split()[0]
        self.assertEqual(recorded, hashlib.sha256(self.ZIP.read_bytes()).hexdigest())


class Release13Tests(Release12Tests):
    """DX 1.3: Menu (the same build as DX 1.1 and 1.2) and the new Stealth version (FLICKER)."""
    VERSIONS = {"menu": "dx-font-build-07_2026-12-30_1007", "stealth": "dx-color-build-06_2026-12-31_1231"}
    ZIP = ROOT / "Releases/BabyPacManDX-v1.3.zip"
    NAME = "BabyPacManDX-v1.3"
    TITLE = "# Baby Pac-Man DX 1.3"
    HEADINGS = ("## DX 1.3", "## DX 1.2", "## DX 1.1", "## DX 1.0")
    CURRENT = True

    def test_readme_names_the_flicker_setting(self):
        readme = self.package.read(f"{self.NAME}/README.txt").decode()
        self.assertIn("FLICKER", readme)


if __name__ == "__main__":
    unittest.main()
