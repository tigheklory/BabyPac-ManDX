import hashlib
from pathlib import Path
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
NAME = "BabyPacManDX-Sound-v1.0"
ZIP = ROOT / f"Releases/{NAME}.zip"
ACCEPTED = ("a17f421a55118c5291e3e99ecfe6ce46ec3212a40f8508cfd7b4f8b459af54b6",   # sound-build-20
            "5568481bb5b3d9f1fd2f8c99c1a49d1693c64875cbbb2d6e04945d1e74f6c6a5")   # sound-build-26


class SoundReleaseZipTests(unittest.TestCase):
    def setUp(self):
        self.package = zipfile.ZipFile(ZIP)
        self.addCleanup(self.package.close)

    def test_holds_only_the_script_and_text(self):
        self.assertEqual(sorted(self.package.namelist()),
                         sorted(f"{NAME}/{n}" for n in ("README.txt", "CHECKSUMS.txt", "make_sound_rom.py")))

    def test_script_is_the_one_in_the_repository(self):
        self.assertEqual(self.package.read(f"{NAME}/make_sound_rom.py"),
                         (ROOT / "tools/sound/make_sound_rom.py").read_bytes())

    def test_checksums_list_the_accepted_builds(self):
        text = self.package.read(f"{NAME}/CHECKSUMS.txt").decode()
        self.assertEqual(text.replace("\r\n", "\n"), (ROOT / "Releases/SOUND_CHECKSUMS.txt").read_text())
        for digest in ACCEPTED:
            self.assertIn(digest, text)

    def test_sha256_file_matches_the_zip(self):
        recorded = (ROOT / f"Releases/{NAME}.zip.sha256").read_text().split()[0]
        self.assertEqual(recorded, hashlib.sha256(ZIP.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
