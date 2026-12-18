import json
from pathlib import Path
import random
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/graphics"))
import pack_mazes  # noqa: E402

ARCHIVE = ROOT / "roms/babypac.zip"


class PackingModel(unittest.TestCase):
    def test_packed_writes_equal_the_original_writes(self):
        generator = random.Random(18)
        shapes = [bytes(generator.randrange(256) for _ in range(8)) for _ in range(40)] + [bytes(8)]
        bitmap = b"".join(generator.choice(shapes) for _ in range(336))
        at = 0xC100
        rom = bytearray(0x8000)
        blob = pack_mazes.pack(bitmap, at)
        rom[at - 0x8000:at - 0x8000 + len(blob)] = blob
        self.assertEqual(pack_mazes.packed_writes(bytes(rom), at), pack_mazes.original_writes(bitmap))
        unique = len({bitmap[i:i + 8] for i in range(0, 2688, 8)})
        self.assertEqual(len(blob), 672 + 8 * unique)

    def test_mirror_pass_reverses_bands_and_cell_bytes(self):
        bitmap = bytes(range(256)) * 10 + bytes(128)
        writes = pack_mazes.original_writes(bitmap)
        self.assertEqual(len(writes), 2 * 2688)
        self.assertEqual(writes[0], (0x2020, bitmap[0]))
        # The first mirror write is band 11, cell 0, byte 7.
        self.assertEqual(writes[2688], (0x2C20, bitmap[11 * 224 + 7]))


@unittest.skipUnless(ARCHIVE.exists(), "needs the owner's babypac.zip")
class PackedBuild(unittest.TestCase):
    def test_build_04_packs_and_frees_space(self):
        spec = json.loads(pack_mazes.SPEC.read_text())
        _, changes, report, listing = pack_mazes.declared(spec)
        self.assertGreaterEqual(report["free"]["bytes"], 3500)
        self.assertEqual({c["semantic_symbol"] for c in changes if c["id"].startswith("maze_pack_")},
                         {"MAZE_PACK_REGION", "MAZE_PACK_STUB", "MAZE_PACK_POINTERS"})
        self.assertNotIn("maze_data_c010", {c["id"] for c in changes})


class EyeArtConversion(unittest.TestCase):
    def test_portrait_and_native_round_trip(self):
        import build_eyes
        generator = random.Random(5)
        pattern = bytes(generator.randrange(256) for _ in range(32))
        self.assertEqual(build_eyes.native_bytes(build_eyes.portrait_rows(pattern)), pattern)

    @unittest.skipUnless(ARCHIVE.exists(), "needs the owner's babypac.zip")
    def test_tracked_eye_art_builds_nine_slots(self):
        import build_eyes
        spec = json.loads(build_eyes.SPEC.read_text())
        _, _, report, _ = build_eyes.declared(spec)
        self.assertEqual(len(report["slots"]), 9)
        self.assertEqual(report["loader_and_table"]["start"], "$D176")


if __name__ == "__main__":
    unittest.main()
