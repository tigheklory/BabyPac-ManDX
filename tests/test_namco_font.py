from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/graphics"))
import apply_namco_font as font  # noqa: E402

PUCKMAN = ROOT / "roms/puckman.zip"
ACCEPTED_U12 = "b3a43e9f492f35c7a5baa625538ed029b750482040a9369de8f72a6ef74199f4"  # dx-font-build-01


def decode(cell: bytes) -> list[str]:
    """16 font bytes -> the 8x16 portrait cell, inverse of cell_bytes."""
    rows = []
    for y in range(16):
        half, x = divmod(y, 8)
        rows.append("".join("#" if cell[half * 8 + 7 - col] >> (7 - x) & 1 else "." for col in range(8)))
    return rows


class CellTests(unittest.TestCase):
    def test_authored_glyphs_land_in_rows_4_to_10_columns_0_to_6(self):
        for glyph in (font.AMPERSAND, font.PERIOD):
            rows = decode(font.cell_bytes(glyph))
            self.assertEqual(rows[font.TOP:font.TOP + 7], [g + "." for g in glyph])
            self.assertTrue(all(set(r) == {"."} for r in rows[:font.TOP] + rows[font.TOP + 7:]))

    def test_original_baby_glyph_decodes_upright(self):
        # Baby's own 'A' (glyph 10) is 7x10 at rows 3-12, as measured from the ROM.
        with zipfile.ZipFile(ROOT / "roms/babypac.zip") as z:
            u12 = z.read(font.U12)
        rows = decode(u12[font.FONT + 160:font.FONT + 176])
        self.assertEqual(rows[3], "..###...")
        self.assertEqual(rows[12], "##...##.")
        self.assertTrue(all(set(r) == {"."} for r in rows[:3] + rows[13:]))

    def test_balance_makes_the_chip_sum_ff(self):
        rom = bytearray(range(256)) * 32
        font.balance(rom)
        self.assertEqual(sum(rom) & 0xFF, 0xFF)


@unittest.skipUnless(PUCKMAN.exists() and font.BASE.exists(), "needs the owner's puckman.zip and dx-build-14")
class BuildTests(unittest.TestCase):
    def test_builds_the_accepted_u12_and_reuses_it(self):
        with tempfile.TemporaryDirectory() as parent:
            first = font.build(PUCKMAN, font.BASE, Path(parent))
            again = font.build(PUCKMAN, font.BASE, Path(parent))
            self.assertEqual(first["u12_sha256"], ACCEPTED_U12)
            self.assertEqual(again["status"], "unchanged")
            u12 = Path(first["output_directory"], "roms", font.U12).read_bytes()
            self.assertEqual(sum(u12) & 0xFF, 0xFF)
            a = decode(u12[font.FONT + 160:font.FONT + 176])  # Namco 'A'
            self.assertEqual(a[font.TOP:font.TOP + 7],
                             ["..###...", ".##.##..", "##...##.", "##...##.", "#######.", "##...##.", "##...##."])

    def test_refuses_a_set_without_the_namco_font(self):
        with tempfile.TemporaryDirectory() as parent:
            bad = Path(parent, "bad.zip")
            with zipfile.ZipFile(bad, "w") as z:
                z.writestr("pacman.5e", bytes(0x1000))
            with self.assertRaises(font.FontError):
                font.build(bad, font.BASE, Path(parent))


if __name__ == "__main__":
    unittest.main()
