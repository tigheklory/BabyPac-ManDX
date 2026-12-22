import hashlib
from pathlib import Path
import sys
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/sound"))
import build_tune_up as tune  # noqa: E402

ARCHIVE = ROOT / "roms/babypac.zip"
EXPECTED = "ce38367dc1886e08c05b26b5ab653a992e6b000c2bf7fe5f4694cb63b9992093"  # sound-build-04


@unittest.skipUnless(ARCHIVE.exists(), "needs the owner's original babypac.zip")
class TuneUpTests(unittest.TestCase):
    def setUp(self):
        with zipfile.ZipFile(ARCHIVE) as package:
            self.original = package.read(tune.U29)
        self.new, self.rows = tune.tune_up(self.original)

    def test_reproduces_sound_build_04(self):
        self.assertEqual(hashlib.sha256(self.new).hexdigest(), EXPECTED)

    def test_rom_test_sum_still_passes(self):
        self.assertEqual((sum(self.new) + 1) & 0xFF, 0)

    def test_changes_only_the_tune(self):
        allowed = [(0xF600, 0xF7A8), (0xFA08, 0xFA0A), (0xFA5E, 0xFA61),
                   (0xFB00, 0xFB00 + len(tune.ENDING_CODE)), (tune.BALANCE, tune.BALANCE + 1)]
        for offset, (a, b) in enumerate(zip(self.original, self.new)):
            if a != b:
                address = tune.BASE + offset
                self.assertTrue(any(lo <= address < hi for lo, hi in allowed), f"${address:04X}")
        self.assertEqual(len(self.rows), 106)  # 53 rows, two voices


if __name__ == "__main__":
    unittest.main()
