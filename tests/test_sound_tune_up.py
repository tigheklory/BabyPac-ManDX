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


sys.path.insert(0, str(ROOT / "tools/sound"))
import build_tune_bass as bass  # noqa: E402

BASS_EXPECTED = "174294e704a49791585d1de196642eb14d9b4883dc9dc88227a5ef3881f57dbd"  # sound-build-07


@unittest.skipUnless(ARCHIVE.exists(), "needs the owner's original babypac.zip")
class TuneBassTests(unittest.TestCase):
    def setUp(self):
        with zipfile.ZipFile(ARCHIVE) as package:
            self.original = package.read(bass.U29)
        self.new, self.info = bass.build(self.original, pad=1)

    def test_reproduces_sound_build_07(self):
        self.assertEqual(hashlib.sha256(self.new).hexdigest(), BASS_EXPECTED)

    def test_rom_test_sum_still_passes(self):
        self.assertEqual((sum(self.new) + 1) & 0xFF, 0)

    def test_changes_only_the_tune_and_free_space(self):
        allowed = [(0xF600, 0xF7A8), (0xF9C4, 0xF9C7), (0xFB00, 0xFFF0)]
        for offset, (a, b) in enumerate(zip(self.original, self.new)):
            if a != b:
                address = bass.BASE + offset
                self.assertTrue(any(lo <= address < hi for lo, hi in allowed), f"${address:04X}")

    def test_no_clipping(self):
        pages = bass.pages(self.original)
        peak = max(abs(x - 128) for x in pages[bass.BASS_PAGE]) * bass.VSTART / 256 + bass.MELODY_AMP
        self.assertLessEqual(peak, 126)


import make_sound_rom as release  # noqa: E402

PUCKMAN = ROOT / "roms/puckman.zip"
RELEASE_EXPECTED = "e9d5095617570e186e82b217a0732166b554812691a318e4eef47af1c6fd4bee"  # sound-build-22
HYBRID_EXPECTED = "ecdd98314e965e64f9a1e459e40a6ea29d0a847f9741bb9c748dfb87a928524c"  # sound-build-23
MSPACMAN = ROOT / "roms/mspacman.zip"


@unittest.skipUnless(ARCHIVE.exists() and PUCKMAN.exists(), "needs the owner's babypac.zip and puckman.zip")
class SoundRomTests(unittest.TestCase):
    def setUp(self):
        self.original = release.read_files(ARCHIVE)[release.U29]
        pac = release.read_files(PUCKMAN)
        self.prom = release.find(pac, release.PROM_SHA256, release.PROM_NAMES)
        self.fx = release.find_fx(pac)
        self.new = release.build(self.original, self.prom, self.fx)

    def test_reproduces_sound_build_22(self):
        self.assertEqual(hashlib.sha256(self.new).hexdigest(), RELEASE_EXPECTED)

    def test_rom_test_sum_still_passes(self):
        self.assertEqual((sum(self.new) + 1) & 0xFF, 0)

    def test_changes_only_hooks_tune_area_and_free_space(self):
        allowed = [(0xE010, 0xE024), (0xE1AC, 0xE1AF), (0xE1D1, 0xE1D4), (0xE213, 0xE216),
                   (0xE219, 0xE21C), (0xE8D7, 0xE900), (0xF600, 0xFA64), (0xFB00, 0xFFF0)]
        for offset, (a, b) in enumerate(zip(self.original, self.new)):
            if a != b:
                address = release.BASE + offset
                self.assertTrue(any(lo <= address < hi for lo, hi in allowed), f"${address:04X}")

    def test_rejects_other_roms(self):
        with self.assertRaises(release.Stop):
            release.build(self.new, self.prom, self.fx)
        with self.assertRaises(release.Stop):
            release.build(self.original, b"\x00" * 256, self.fx)
        with self.assertRaises(release.Stop):
            release.build(self.original, self.prom, b"\x00" * 144)

    def test_effects_match_the_pacman_trace(self):
        # Runtime observation (MAME, puckman): the first siren and the dot halves, Hz per frame.
        siren = [round(x) for x in release.pacman_effect(self.fx, 0x3B30 + 8 * release.REC_SIREN, 23)]
        self.assertEqual(siren[:11], [422, 469, 516, 562, 609, 656, 703, 750, 797, 844, 891])
        rise = [round(x) for x in release.pacman_effect(self.fx, 0x3B30 + 8 * (release.REC_DOT_A + 1))]
        self.assertEqual(rise, [164, 234, 305, 375, 445])

    def test_credit_is_at_pacman_voice_1_pitch(self):
        # Runtime observation (MAME, puckman): voice 1's register during the credit sound.
        records = release.effect_records(self.fx)
        self.assertEqual(records[8:16], bytes([0x32]) + self.fx[9:16])   # octave 7 -> 3
        credit = [round(x, 1) for x in release.pacman_effect(records, 0x3B30 + 8 * release.REC_CREDIT)]
        self.assertEqual(credit, [316.4, 257.8, 199.2, 140.6, 82.0, 23.4, 82.0, 140.6, 199.2,
                                  257.8, 316.4, 375.0, 433.6])

    def test_volume_table(self):
        table = self.new[0xE8D7 - release.BASE:0xE8F7 - release.BASE]
        self.assertEqual(list(table[:16]), [v * 12 for v in range(16)])
        self.assertEqual(list(table[16:]), [v * 90 >> 4 for v in range(16)])

    def test_idle_hook_restarts_the_stack(self):
        idle = int.from_bytes(self.new[0xE1D2 - release.BASE:0xE1D4 - release.BASE], "big")
        self.assertEqual(self.new[idle - release.BASE:idle - release.BASE + 3], b"\x8e\x00\xff")


@unittest.skipUnless(ARCHIVE.exists() and PUCKMAN.exists() and MSPACMAN.exists(),
                     "needs the owner's babypac.zip, puckman.zip and mspacman.zip")
class HybridSoundRomTests(unittest.TestCase):
    def setUp(self):
        self.original = release.read_files(ARCHIVE)[release.U29]
        pac = release.read_files(PUCKMAN)
        self.prom = release.find(pac, release.PROM_SHA256, release.PROM_NAMES)
        self.fx = release.find_fx(pac)
        self.ms_files = release.read_files(MSPACMAN)
        self.ms_fx = release.find_ms_fx(self.ms_files)
        self.new = release.build(self.original, self.prom, self.fx, self.ms_fx)

    def test_reproduces_sound_build_23(self):
        self.assertEqual(hashlib.sha256(self.new).hexdigest(), HYBRID_EXPECTED)

    def test_takes_only_frightened_and_ghost_eaten_from_ms_pacman(self):
        mixed, pure = release.effect_records(self.fx, self.ms_fx), release.effect_records(self.fx)
        changed = [n for n in range(16) if mixed[8 * n:8 * n + 8] != pure[8 * n:8 * n + 8]]
        self.assertEqual(changed, [7, 13])
        self.assertEqual(mixed[56:64], bytes.fromhex("2400060802000A00"))   # frightened
        self.assertEqual(mixed[104:112], bytes.fromhex("5600020A07030C00"))  # ghost eaten

    def test_mspacman_zip_also_serves_as_the_pacman_input(self):
        self.assertEqual(release.find_fx(self.ms_files), self.fx)
        self.assertEqual(release.find(self.ms_files, release.PROM_SHA256, release.PROM_NAMES), self.prom)

    def test_rejects_a_wrong_table(self):
        with self.assertRaises(release.Stop):
            release.build(self.original, self.prom, self.fx, self.fx)
