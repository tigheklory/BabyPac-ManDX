import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/graphics"))
import baby_maze  # noqa: E402
import extract_maze_graphics as export  # noqa: E402

SPEC = json.loads(export.SPEC.read_text())
ARCHIVE = ROOT / "roms/babypac.zip"


class HelperTests(unittest.TestCase):
    def test_portrait_mapping(self):
        self.assertEqual(export.portrait_point(32, 191), (0, 0))
        self.assertEqual(export.portrait_point(255, 0), (191, 223))

    def test_tile_names(self):
        def name(rows):
            return export.describe(export.graphics.Image.frombytes("L", (8, 8), bytes(int(c) for row in rows for c in row)))
        self.assertEqual(name(["11000000"] * 8), "straight-vertical")
        self.assertEqual(name(["11111111"] + ["00000000"] * 7), "straight-horizontal")
        self.assertEqual(name(["11000000"] + ["00000000"] * 7), "corner-NW")
        self.assertEqual(name(["11111111"] * 8), "solid")

    def test_working_artwork_is_created_once(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "working-artwork/maze-1_EDIT.png"
            self.assertTrue(export.create_once(path, b"first"))
            self.assertFalse(export.create_once(path, b"second"))
            self.assertEqual(path.read_bytes(), b"first")

    def test_open_raster_layers(self):
        red, clear = Image.new("RGBA", (4, 4), (255, 0, 0, 255)), Image.new("RGBA", (4, 4), (0, 0, 255, 255))
        data = export.open_raster([("bottom", red, True), ("top", clear, False)])
        with zipfile.ZipFile(io.BytesIO(data)) as package:
            first = package.infolist()[0]
            self.assertEqual((first.filename, first.compress_type), ("mimetype", zipfile.ZIP_STORED))
            stack = package.read("stack.xml").decode()
            self.assertLess(stack.index("top"), stack.index("bottom"))
            with Image.open(io.BytesIO(package.read("mergedimage.png"))) as merged:
                self.assertEqual(merged.getpixel((0, 0)), (255, 0, 0, 255))


@unittest.skipUnless(ARCHIVE.exists(), "owner-supplied ROMs are absent")
class RomTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = export.load_rom(SPEC, ARCHIVE)

    def test_layers_recombine_to_the_stored_bitmap(self):
        for number in (1, 2, 3):
            art = export.BabyArt(self.rom, SPEC, number, number)
            layers = art.layers()
            parts = [layers[name] for name in ("walls", "ghost-house", "escape-routes", "escape-doors")]
            self.assertEqual(len(art.maze.pellets), art.maze.pellet_count)
            for y in range(192):
                for x in range(32, 256):
                    offset = baby_maze.pattern_offset(x, y)
                    if offset in art.energizer_cells:
                        continue
                    hits = sum(part.getpixel(export.portrait_point(x, y))[3] > 0 for part in parts)
                    self.assertEqual(hits, baby_maze.pixel(art.maze.patterns, x, y))

    def test_corridor_centers_hold_no_wall_ink(self):
        for number in (1, 2, 3):
            art = export.BabyArt(self.rom, SPEC, number, number)
            self.assertFalse([point for point in art.corridor() if baby_maze.pixel(art.maze.patterns, *point)])

    def test_manifest_addresses_and_protected_working_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            edited = root / "working-artwork/maze-2_EDIT.png"
            edited.parent.mkdir(parents=True)
            edited.write_bytes(b"Tighe's art")
            result = export.extract_baby(export.Writer(root), SPEC, self.rom)
            self.assertEqual(edited.read_bytes(), b"Tighe's art")
            self.assertNotIn("maze-2_EDIT.png", result["working_files_created"])
            byte = lambda address, count=1: self.rom[address - 0x8000:address - 0x8000 + count]
            for number in (1, 2, 3):
                folder = root / f"baby-pac-man/complete-mazes/maze-{number}"
                manifest = json.loads((folder / f"maze-{number}_manifest.json").read_text())
                self.assertEqual(len(manifest["cells"]), 24 * 28)
                for cell in manifest["cells"]:
                    stored = byte(int(cell["pattern_rom"], 0), 8)
                    mirrored = cell["mirrored_from_right_half"]
                    self.assertEqual((stored[::-1] if mirrored else stored).hex(), cell["pattern"])
                    column = int(cell["pattern_vram"], 0) >> 3 & 31
                    value = byte(int(cell["color_rom"], 0))[0] >> (0 if column % 2 else 4) & 15
                    slots = [value >> 2, value & 3]
                    self.assertEqual(slots[::-1] if mirrored else slots, cell["color_slots"])
                with Image.open(folder / f"maze-{number}_complete.png") as image:
                    self.assertEqual(image.size, (192, 224))


if __name__ == "__main__":
    unittest.main()
