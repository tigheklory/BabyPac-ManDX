import hashlib
from pathlib import Path
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
NAME = "BabyPacManDX-Sound-v1.0"
ZIP = ROOT / f"Releases/{NAME}.zip"
SCRIPT_SHA256 = "a5f54b77d2aca0ce202025d3f976a9b63b88a780fd08534427db101356d9d88a"
ACCEPTED = ("a17f421a55118c5291e3e99ecfe6ce46ec3212a40f8508cfd7b4f8b459af54b6",   # sound-build-20
            "5568481bb5b3d9f1fd2f8c99c1a49d1693c64875cbbb2d6e04945d1e74f6c6a5")   # sound-build-26


class SoundReleaseZipTests(unittest.TestCase):
    def setUp(self):
        self.package = zipfile.ZipFile(ZIP)
        self.addCleanup(self.package.close)

    def test_holds_only_the_script_and_text(self):
        self.assertEqual(sorted(self.package.namelist()),
                         sorted(f"{NAME}/{n}" for n in ("README.txt", "CHECKSUMS.txt", "make_sound_rom.py")))

    def test_script_is_the_released_one(self):
        # tools/sound/make_sound_rom.py at tag sound-v1.0; the repository's copy has moved on.
        data = self.package.read(f"{NAME}/make_sound_rom.py")
        self.assertEqual(hashlib.sha256(data).hexdigest(), SCRIPT_SHA256)

    @unittest.skipUnless(all((ROOT / "roms" / n).exists() for n in ("babypac.zip", "puckman.zip", "mspacman.zip")),
                         "needs the owner's babypac.zip, puckman.zip and mspacman.zip")
    def test_released_script_makes_the_accepted_builds(self):
        import importlib.util, tempfile
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "make_sound_rom.py"
            path.write_bytes(self.package.read(f"{NAME}/make_sound_rom.py"))
            spec = importlib.util.spec_from_file_location("released_sound", path)
            sound = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(sound)
        baby, pac, ms = (sound.read_files(ROOT / "roms" / n) for n in ("babypac.zip", "puckman.zip", "mspacman.zip"))
        u29, prom, fx = baby[sound.U29], sound.find(pac, sound.PROM_SHA256, sound.PROM_NAMES), sound.find_fx(pac)
        self.assertEqual(sound.sha(sound.build(u29, prom, fx)), ACCEPTED[0])
        self.assertEqual(sound.sha(sound.build(u29, prom, fx, sound.find_ms_fx(ms))), ACCEPTED[1])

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
