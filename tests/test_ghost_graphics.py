import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/graphics"))
import build_ghost_artwork as artwork  # noqa: E402
import extract_ghost_graphics as extract  # noqa: E402

ARCHIVE = ROOT / "roms/babypac.zip"


class DecoderTests(unittest.TestCase):
    def test_tms_layout_and_portrait_round_trip(self):
        raw = bytes([0x80] + [0] * 15 + [0] * 15 + [0x01])  # native top-left, bottom-right
        native = extract.tms_sprite(raw)
        self.assertEqual((native.getpixel((0, 0)), native.getpixel((15, 15)), sum(native.tobytes())), (1, 1, 2))
        upright = extract.portrait(native)
        self.assertEqual((upright.getpixel((15, 0)), upright.getpixel((0, 15))), (1, 1))
        every = bytes((index * 73 + 5) & 0xFF for index in range(32))
        self.assertEqual(extract.tms_bytes(extract.landscape(extract.portrait(extract.tms_sprite(every)))), every)

    def test_pac_planes_and_strips(self):
        raw = bytearray(64)
        raw[8] = 0x88  # first strip, top row, both planes of x=0
        raw[24 + 32 + 7] = 0x10  # strip for x=8..11 is 16; x=12..15 is at 0 and 32
        image = extract.pac_pixels(bytes(raw), True)
        self.assertEqual(image.getpixel((0, 0)), 3)
        self.assertEqual(image.getpixel((11, 15)), 2)
        self.assertEqual(sum(value > 0 for value in image.tobytes()), 2)

    def test_lookup_zero_is_transparent(self):
        palette = extract.pac_palette(bytes([0, 1, 0, 1]), bytes([0, 0xFF]), 0)
        self.assertEqual(palette, [extract.CLEAR, (255, 255, 255, 255)] * 2)


class OutputTests(unittest.TestCase):
    def test_never_replaces_different_files_or_working_artwork(self):
        with tempfile.TemporaryDirectory() as directory:
            writer = extract.Writer(Path(directory))
            writer.image("a.png", Image.new("RGBA", (2, 2)))
            writer.image("a.png", Image.new("RGBA", (2, 2)))
            self.assertEqual((writer.written, writer.unchanged), (1, 1))
            with self.assertRaises(extract.ExtractionError):
                writer.image("a.png", Image.new("RGBA", (2, 2), extract.INK))
            with self.assertRaises(extract.ExtractionError):
                writer.data("working-artwork/mine.png", b"")

    def test_pac_path_with_authored_data(self):
        """Runs the whole Pac-Man path on made-up ROM data, then on none."""
        spec = json.loads(extract.PAC_SPEC.read_text())
        made_up = {"tiles": bytes(range(256)) * 16, "sprites": bytes(range(255, -1, -1)) * 16,
                   "colors": bytes(range(32)), "lookup": bytes(index & 15 for index in range(256))}
        for name, data in made_up.items():
            spec["source"]["components"][name]["alternatives"] = [[[name, hashlib.sha1(data).hexdigest()]]]
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (base / "spec.json").write_text(json.dumps(spec))
            with zipfile.ZipFile(base / "roms.zip", "w") as package:
                for name, data in made_up.items():
                    package.writestr(name, data)
            writer = extract.Writer(base / "out")
            (base / "out/pac-man").mkdir(parents=True)
            self.assertEqual(extract.extract_pac(writer, [])["status"], "missing ROMs")
            self.assertTrue((base / "out/pac-man/MISSING_ROMS.txt").exists())
            with mock.patch.object(extract, "PAC_SPEC", base / "spec.json"):
                result = extract.extract_pac(writer, [base / "roms.zip"])
            self.assertEqual((result["status"], result["patterns"]), ("complete", len(spec["frames"])))
            self.assertFalse((base / "out/pac-man/MISSING_ROMS.txt").exists())
            manifest = json.loads((base / "out/pac-man/manifest.json").read_text())
            self.assertEqual(sum(len(item["previews"]) for item in manifest["frames"]), result["previews"])
            intro = next(item for item in manifest["frames"] if item["name"] == "introduction_ghost")
            self.assertEqual(intro["size"], [16, 24])


class ArtworkTests(unittest.TestCase):
    @staticmethod
    def png(pixels, size=(16, 16)):
        image = Image.new("RGBA", size)
        for place, color in pixels.items():
            image.putpixel(place, color)
        stream = io.BytesIO()
        image.save(stream, "PNG")
        return stream.getvalue()

    def test_shift_and_faint_pixels(self):
        mask = artwork.corrected(self.png({(2, 5): extract.INK, (8, 13): (255, 255, 255, 12)}), 1)
        self.assertEqual((mask.getpixel((3, 5)), sum(mask.tobytes())), (1, 1))

    def test_rejects_unusable_art(self):
        for data, shift in ((self.png({}, (16, 17)), 0), (self.png({}), 0),
                            (self.png({(0, 0): extract.INK, (1, 0): (255, 0, 0, 255)}), 0),
                            (self.png({(15, 0): extract.INK}), 1)):
            with self.assertRaises(artwork.ArtworkError):
                artwork.corrected(data, shift)


@unittest.skipUnless(ARCHIVE.exists(), "owner-supplied ROMs are absent")
class RomTests(unittest.TestCase):
    def test_baby_export_matches_rom_and_keeps_margins(self):
        with tempfile.TemporaryDirectory() as directory, zipfile.ZipFile(ARCHIVE) as package:
            rom = package.read("891-06-u12.764")
            root = Path(directory)
            self.assertEqual(extract.extract_baby(extract.Writer(root), ARCHIVE)["patterns"], 7)
            manifest = json.loads((root / "baby-pac-man/manifest.json").read_text())
            for frame in manifest["frames"]:
                offset = int(frame["rom"]["member_offset"], 0)
                self.assertEqual(offset, 0x14C2 + int(frame["sat_pattern_index"], 0) * 8)
                for item in [frame["original"], frame["mask"], *frame["previews"]]:
                    with Image.open(root / item["file"]) as image:
                        self.assertEqual(image.size, (16, 16))
                        if item is frame["mask"]:
                            self.assertEqual(image.mode, "1")
                            bits = image.convert("L")
                        else:
                            self.assertEqual(image.mode, "RGBA")
                            bits = image.getchannel("A")
                        mask = bits.point(lambda value: value // 255)
                        self.assertEqual(extract.tms_bytes(extract.landscape(mask)), rom[offset:offset + 32])


if __name__ == "__main__":
    unittest.main()
