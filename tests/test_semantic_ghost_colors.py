"""Prompt 0026 ghost-color specification and writer-audit tests."""

import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/semantic"))
import build_ghost_colors as colors  # noqa: E402
import rom_remapper  # noqa: E402


class GhostColorSpecification(unittest.TestCase):
    def setUp(self):
        self.spec = rom_remapper.read_json(colors.SPEC)

    def synthetic_image(self):
        """An otherwise empty image holding only the twelve original color bytes."""
        image = bytearray(0x8000)
        for ghost in self.spec["ghosts"]:
            for state, value in ghost["original"].items():
                image[int(ghost[state], 0) - colors.BASE] = int(value, 0)
        return image

    def test_requested_colors(self):
        self.assertEqual({item["name"]: item["color"] for item in self.spec["ghosts"]},
                         {"Binky": "0x08", "Pippy": "0x0D", "Dinky": "0x07", "Sly": "0x0A"})

    def test_only_binky_and_sly_bytes_change(self):
        changes = colors.replacements(self.spec, bytes(self.synthetic_image()))
        self.assertEqual({item["original"]["start"]: item["source"]["hex"] for item in changes},
                         {"0x9011": "08", "0xA665": "08", "0xAD49": "08",
                          "0x9015": "0a", "0xA674": "0a", "0xB0C3": "0a"})

    def test_wrong_original_byte_is_rejected(self):
        image = self.synthetic_image()
        image[0xA674 - colors.BASE] = 0x03
        with self.assertRaises(colors.GhostColorError):
            colors.replacements(self.spec, bytes(image))

    def test_early_clock_bit_is_never_discarded(self):
        image, spec = self.synthetic_image(), copy.deepcopy(self.spec)
        image[0x9011 - colors.BASE] = 0x86
        spec["ghosts"][0]["original"]["spawn"] = "0x86"
        with self.assertRaisesRegex(colors.GhostColorError, "non-color attribute"):
            colors.replacements(spec, bytes(image))


@unittest.skipUnless(colors.ARCHIVE.exists(), "owner-supplied ROM archive not present")
class OriginalRomWriters(unittest.TestCase):
    def setUp(self):
        self.spec = rom_remapper.read_json(colors.SPEC)
        semantic = rom_remapper.read_json(colors.SEMANTIC_SPEC)
        self.image, _, _ = rom_remapper.load_archive(semantic, colors.ARCHIVE)
        tables = colors.discovery.load_tables(
            self.image, colors.BASE, rom_remapper.read_json(colors.TABLE_SPEC)["dispatch_tables"])
        self.instructions = colors.discovery.traverse(self.image, colors.BASE, tables)

    def test_every_ghost_color_writer_is_declared(self):
        writers = colors.sat_writers(self.image, self.instructions)
        colors.check_writers(self.spec, writers, original=True)

    def test_undeclared_writer_is_rejected(self):
        writers = colors.sat_writers(self.image, self.instructions)
        writers.append({"call": 0x8000, "offset": 0x03, "immediate": 0x06})
        with self.assertRaises(colors.GhostColorError):
            colors.check_writers(self.spec, writers, original=True)


if __name__ == "__main__":
    unittest.main()
