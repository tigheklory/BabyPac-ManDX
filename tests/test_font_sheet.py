from pathlib import Path
import random
import sys
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/graphics"))
import apply_namco_font as font  # noqa: E402
import font_sheet as sheet  # noqa: E402


def random_table(seed: int) -> bytes:
    rng = random.Random(seed)
    return bytes(rng.randrange(256) for _ in range(sheet.GLYPHS * 16))


class SheetTests(unittest.TestCase):
    def test_decode_and_encode_are_inverse(self):
        table = random_table(1)
        self.assertEqual(sheet.encode(sheet.decode(table)), table)

    def test_encode_matches_the_font_builders_cell_layout(self):
        glyph = font.AMPERSAND
        cell = [[0] * 8 for _ in range(16)]
        for r, row in enumerate(glyph):
            for c, ch in enumerate(row):
                cell[font.TOP + r][c] = ch == "#"
        cells = [cell] + [[[0] * 8 for _ in range(16)] for _ in range(sheet.GLYPHS - 1)]
        self.assertEqual(sheet.encode(cells)[:16], font.cell_bytes(glyph))

    def test_sheet_round_trip_and_layout(self):
        table = random_table(2)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "font.png"
            sheet.write_sheet(path, sheet.decode(table))
            self.assertEqual(Image.open(path).size, sheet.SIZE)
            self.assertEqual(sheet.encode(sheet.read_sheet(path)), table)

    def test_slots_do_not_overlap_and_fit(self):
        seen = {sheet.slot(i) for i in range(sheet.GLYPHS)}
        self.assertEqual(len(seen), sheet.GLYPHS)
        self.assertEqual(sheet.slot(10), (0, 1))     # A
        self.assertEqual(sheet.slot(35), (12, 2))    # Z
        self.assertEqual(sheet.slot(37), (1, 3))     # &

    def test_grey_pixel_in_a_cell_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "font.png"
            sheet.write_sheet(path, sheet.decode(random_table(3)))
            image = Image.open(path).convert("RGB")
            x0, y0 = sheet.origin(37)
            image.putpixel((x0 + 2, y0 + 5), (200, 200, 200))
            image.save(path)
            with self.assertRaisesRegex(sheet.SheetError, "'&' row 5 column 2"):
                sheet.read_sheet(path)


    def test_tighes_sheet_is_the_builders_default_and_reads(self):
        self.assertEqual(font.SHEET, ROOT / "specs/graphics/dx_font.png")
        cells = sheet.read_sheet(font.SHEET)
        self.assertEqual(len(sheet.encode(cells)), sheet.GLYPHS * 16)
        self.assertFalse(any(any(row) for row in cells[36]))   # the blank stays blank


if __name__ == "__main__":
    unittest.main()
