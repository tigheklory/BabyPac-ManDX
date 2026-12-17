import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/graphics"))
import baby_maze  # noqa: E402
import build_maze_artwork as builder  # noqa: E402
import extract_maze_graphics as export  # noqa: E402

SPEC = json.loads(builder.SPEC.read_text())
ARCHIVE = ROOT / "roms/babypac.zip"
BLUE, PINK = (33, 33, 255), (255, 121, 120)


class NamingTests(unittest.TestCase):
    def test_new_builds_are_numbered_and_stamped(self):
        from datetime import datetime
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            for name in ("maze-artwork-build-01", "maze-artwork-build-02_2026-12-17_0845", "maze-artwork-build-x"):
                (parent / name).mkdir()
            found = [number for number, _ in builder.artwork.numbered_builds(parent, "maze-artwork-build-")]
            self.assertEqual(found, [1, 2])
            self.assertEqual(builder.artwork.next_build(parent, "maze-artwork-build-", datetime(2026, 12, 17, 9, 5)).name,
                             "maze-artwork-build-03_2026-12-17_0905")


class LayerTests(unittest.TestCase):
    def test_faint_pixels_are_dropped_and_layers_found_by_name(self):
        image = Image.new("RGBA", (192, 224))
        image.putpixel((3, 4), (*BLUE, 250))
        image.putpixel((5, 6), (*BLUE, 5))
        data = export.open_raster([("other", Image.new("RGBA", (192, 224)), True), ("walls", image, True)])
        self.assertEqual(builder.read_layers(data, ("walls",)), [{(3, 4): BLUE}])
        with self.assertRaises(builder.ArtworkError):
            builder.read_layers(data, ("missing",))

    def test_outer_walls(self):
        walls = {(0, 5), (1, 6), (50, 50), (51, 50), (80, 80), (81, 80)}
        self.assertEqual(builder.outer_walls(walls, {(81, 80)}), {(0, 5), (1, 6), (80, 80), (81, 80)})


@unittest.skipUnless(ARCHIVE.exists(), "owner-supplied ROMs are absent")
class RomTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = export.load_rom(json.loads(export.SPEC.read_text()), ARCHIVE)

    def data(self, walls):
        both = dict(walls)
        both.update({(191 - x, y): rgb for (x, y), rgb in walls.items()})
        return builder.maze_data(self.rom, SPEC, 1, both, set())

    def test_rules_are_enforced(self):
        cases = {"halves differ": None, "corridor center": {(8, 10): BLUE}, "energizer cell": {(5, 49): BLUE},
                 "lives icons": {(80, 220): BLUE}, "two wall colors": {(88, 72): PINK, (89, 73): BLUE, (0, 73): BLUE, (1, 73): BLUE, (2, 73): BLUE},
                 "original inner wall areas": {(36, 25): BLUE, (30, 28): BLUE},
                 "unexpected wall color": {(40, 100): (94, 220, 120)}}
        for message, walls in cases.items():
            with self.subTest(message), self.assertRaisesRegex(builder.ArtworkError, message):
                if walls is None:
                    builder.maze_data(self.rom, SPEC, 1, {(40, 100): BLUE}, set())
                else:
                    self.data(walls)

    def test_data_decodes_back_to_the_art(self):
        data = self.data({(1, 100): BLUE, (0, 100): BLUE, (90, 73): PINK, (20, 30): BLUE})
        rom = bytearray(self.rom)
        for start, value in data.items():
            rom[start - 0x8000:start - 0x8000 + len(value)] = value
        maze = baby_maze.decode(bytes(rom), 1)
        original = baby_maze.decode(self.rom, 1)
        cells = export.BabyArt(self.rom, json.loads(export.SPEC.read_text()), 1, 1).energizer_cells
        ink = {export.portrait_point(x, y) for x in range(32, 256) for y in range(192)
               if baby_maze.pattern_offset(x, y) not in cells and baby_maze.pixel(maze.patterns, x, y)}
        self.assertEqual(ink, {(1, 100), (0, 100), (90, 73), (20, 30), (190, 100), (191, 100), (101, 73), (171, 30)})
        for offset in cells:
            self.assertEqual(maze.patterns[offset], original.patterns[offset])
        self.assertEqual(baby_maze.palette(bytes(rom), 1), (0xB1, 0x41, 0x41, 0x41))
        self.assertEqual(baby_maze.palette(bytes(rom), 7), (0xB1, 0x41, 0x11, 0x41))
        self.assertEqual(baby_maze.palette(bytes(rom), 10), (0xB1, 0x41, 0x11, 0x11))
        for level in (2, 3, 5, 6):
            self.assertEqual(baby_maze.palette(bytes(rom), level), baby_maze.palette(self.rom, level))

    @unittest.skipUnless((ROOT / SPEC["mazes"]["1"]["artwork"]).exists(), "tracked artwork is absent")
    def test_build_is_repeatable_and_leaves_the_art_alone(self):
        path = ROOT / SPEC["mazes"]["1"]["artwork"]
        before = path.read_bytes()
        with tempfile.TemporaryDirectory() as directory:
            first = builder.build(SPEC, Path(directory))
            second = builder.build(SPEC, Path(directory))
            self.assertEqual((first["status"], second["status"]), ("created", "unchanged"))
            self.assertRegex(Path(first["output_directory"]).name, r"^maze-artwork-build-01_\d{4}-\d{2}-\d{2}_\d{4}$")
            self.assertIn("built_at", first)
            self.assertEqual(first["output_sha256"], second["output_sha256"])
        self.assertEqual(path.read_bytes(), before)


SPEC_03 = json.loads((ROOT / "specs/graphics/maze_artwork_03.json").read_text())


class MazeTwoTests(unittest.TestCase):
    """Tighe's maze 2: edited, not redrawn, so only his changes are tracked; Ms. Pac-Man-like colors."""

    def test_tracked_document_holds_only_his_changes(self):
        import xml.etree.ElementTree as ElementTree
        import zipfile
        with zipfile.ZipFile(ROOT / SPEC_03["mazes"]["2"]["artwork"]) as package:
            names = [item.get("name") for item in ElementTree.fromstring(package.read("stack.xml")).iter("layer")]
        self.assertEqual(sorted(names), sorted([builder.ADDED, builder.REMOVED, "black background"]))

    def test_colors_are_the_ones_asked_for(self):
        scheme = SPEC_03["mazes"]["2"]["colors"]
        self.assertEqual((scheme["outer_art"], scheme["inner_art"]), ("0x3", "0x7"))   # his green and cyan
        self.assertEqual((scheme["outer"], scheme["inner"], scheme["dots"]), ("0x8", "0xA", "0xF"))
        self.assertEqual(SPEC_03["mazes"]["1"], SPEC["mazes"]["1"])
        self.assertEqual(SPEC_03["door_color"], "0xB")  # maze 1 dots stay light yellow

    @unittest.skipUnless(ARCHIVE.exists(), "owner-supplied ROMs are absent")
    def test_level_colors_keep_hidden_walls(self):
        from build_ghost_artwork import colors, rom_remapper
        original, _, _ = rom_remapper.load_archive(rom_remapper.read_json(colors.SEMANTIC_SPEC), colors.ARCHIVE)
        data, walls, _ = builder.art_data(SPEC_03, original)
        self.assertEqual(len(walls["2"]), 14004)
        for level in (2, 5, 8, 11, 14):
            _, _, two, three = baby_maze.palette(original, level)
            row = data[baby_maze.PALETTES + (level - 1) * 4]
            self.assertEqual(row[2:], bytes((0xF1, 0x81)), level)
            self.assertEqual(row[:2], bytes(0x11 if old == 0x11 else 0xA1 for old in (two, three)), level)


SPEC_04 = json.loads((ROOT / "specs/graphics/maze_artwork_04.json").read_text())


class MazeThreeTests(unittest.TestCase):
    """Tighe's maze 3: edited, original level colors, mirrored from the right half."""

    def test_tracked_document_holds_only_his_changes(self):
        import xml.etree.ElementTree as ElementTree
        import zipfile
        with zipfile.ZipFile(ROOT / SPEC_04["mazes"]["3"]["artwork"]) as package:
            names = [item.get("name") for item in ElementTree.fromstring(package.read("stack.xml")).iter("layer")]
            added = Image.open(io.BytesIO(package.read("mergedimage.png"))).convert("RGBA")
        self.assertEqual(sorted(names), sorted([builder.ADDED, builder.REMOVED, "black background"]))
        self.assertNotIn((255, 255, 255, 255), set(added.getdata()))  # the dots were dropped

    def test_earlier_mazes_and_colors_are_unchanged(self):
        self.assertEqual({k: SPEC_04["mazes"][k] for k in ("1", "2")}, SPEC_03["mazes"])
        self.assertTrue(SPEC_04["mazes"]["3"]["colors"]["keep_original_level_colors"])
        self.assertTrue(SPEC_04["mazes"]["3"]["mirror_right_half"])
        self.assertEqual(SPEC_04["mazes"]["3"]["approved_removals"], [[170, 92]])

    @unittest.skipUnless(ARCHIVE.exists(), "owner-supplied ROMs are absent")
    def test_mirrored_and_keeps_level_colors(self):
        from build_ghost_artwork import colors, rom_remapper
        original, _, _ = rom_remapper.load_archive(rom_remapper.read_json(colors.SEMANTIC_SPEC), colors.ARCHIVE)
        data, walls, _ = builder.art_data(SPEC_04, original)
        three = walls["3"]
        self.assertTrue(all((191 - x, y) in three for x, y in three))
        self.assertNotIn((170, 92), three)
        for level in (3, 6, 9, 12, 15):
            self.assertNotIn(baby_maze.PALETTES + (level - 1) * 4, data, level)


if __name__ == "__main__":
    unittest.main()
