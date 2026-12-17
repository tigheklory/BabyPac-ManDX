import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools/graphics"), str(ROOT / "tools/semantic")]
import build_frightened_ghosts as builder  # noqa: E402
import reference_discovery as discovery  # noqa: E402

SPEC = builder.load_spec()
READY = builder.colors.ARCHIVE.exists() and (ROOT / SPEC["base_build"] / "video_8000.bin").exists()
LWASM = ROOT / ".tools/lwtools-4.25/bin/lwasm"
BASE = 0x8000


def draw(folder, name, box):
    image = Image.new("RGBA", (16, 16))
    image.paste((255, 255, 255, 255), box)
    image.save(folder / name)


def traverse(image):
    tables = builder.rom_remapper.read_json(builder.colors.TABLE_SPEC)["dispatch_tables"]
    return discovery.traverse(image, BASE, discovery.load_tables(image, BASE, tables))


class SourceTests(unittest.TestCase):
    @unittest.skipUnless(LWASM.exists(), "lwasm is not installed")
    def test_recorded_code_matches_its_assembly_source(self):
        for item in SPEC["code"]:
            with tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / "code.bin"
                subprocess.run([LWASM, "--raw", "-o", output, ROOT / item["source"]], check=True)
                self.assertEqual(output.read_bytes().hex(), item["hex"])


@unittest.skipUnless(READY, "local ROMs or the base build are absent")
class BuildTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.art = self.root / "art"
        self.art.mkdir()
        draw(self.art, "frightened_frame-1.png", (2, 2, 14, 9))
        draw(self.art, "frightened_frame-2.png", (2, 7, 14, 14))

    def test_numbering_reuses_same_art_and_never_overwrites(self):
        first = builder.build(SPEC, self.art, self.root / "roms")
        again = builder.build(SPEC, self.art, self.root / "roms")
        stamp = r"_\d{4}-\d{2}-\d{2}_\d{4}$"
        self.assertRegex(first["spec_id"], "^frightened-ghosts-build-01" + stamp)
        self.assertEqual((again["spec_id"], again["status"]), (first["spec_id"], "unchanged"))
        self.assertIn("built_at", first)
        folder = Path(first["output_directory"])
        before = (folder / "video_8000.bin").read_bytes()
        draw(self.art, "frightened_frame-2.png", (3, 7, 14, 14))
        self.assertRegex(builder.build(SPEC, self.art, self.root / "roms")["spec_id"], "^frightened-ghosts-build-02" + stamp)
        self.assertEqual((folder / "video_8000.bin").read_bytes(), before)

    def test_only_declared_bytes_and_instructions_change(self):
        result = builder.build(SPEC, self.art, self.root / "roms")
        new = (Path(result["output_directory"]) / "video_8000.bin").read_bytes()
        old = (ROOT / SPEC["base_build"] / "video_8000.bin").read_bytes()
        allowed = {0xA000, 0xE000}
        for item in SPEC["code"]:
            allowed |= set(range(int(item["start"], 0), int(item["end_exclusive"], 0)))
        calls = {int(call, 0) for group in SPEC["redirected_calls"]["calls"].values() for call in group}
        allowed |= {call + offset for call in calls for offset in (1, 2)}
        for frame in SPEC["frames"]:
            start = 0xF4C2 + int(frame["pattern"], 0) * 8
            allowed |= set(range(start, start + 32))
        self.assertLessEqual({BASE + i for i in range(len(old)) if old[i] != new[i]}, allowed)
        inside = lambda address: 0xBB25 <= address < 0xBB5F or 0xFC22 <= address < 0xFC42
        left = {a: i for a, i in traverse(old).items() if not inside(a) and a not in calls}
        right = {a: i for a, i in traverse(new).items() if not inside(a) and a not in calls}
        self.assertEqual(left, right)

    def test_original_never_selects_the_borrowed_slots(self):
        """No direct sprite-pattern write, template or fruit table gives $EC-$FB."""
        semantic = builder.rom_remapper.read_json(builder.colors.SEMANTIC_SPEC)
        image = builder.rom_remapper.load_archive(semantic, builder.colors.ARCHIVE)[0]
        instructions = traverse(image)
        taken = range(0xEC, 0xFC)
        loads = [a for a, i in instructions.items() if i.raw[0] in (0x86, 0xC6) and i.raw[1] in taken]
        # Reviewed: background color fill, two PIA masks and a Y position.
        self.assertEqual(sorted(loads), [0x80D3, 0xA049, 0xA19A, 0xA491])
        tables = [(0x900E, 40, 2), (0x84EB, 16, 2), (0x98F9, 4, 2), (0x805E, 32, 0), (0x805E, 32, 2),
                  (0x807E, 4, 0), (0x807E, 4, 2), (0x85D6, 32, 0)]
        for start, length, first in tables:
            values = image[start - BASE:start - BASE + length][first::4]
            self.assertFalse([value for value in values if value in taken], f"{start:04X}")
        users = sorted(a for a, i in instructions.items() if i.target is not None and 0xF4C2 <= i.target < 0xFCC2)
        self.assertEqual(users, [0x80F0, 0x9039])

    def test_prepare_keeps_edited_art(self):
        edited = (self.art / "frightened_frame-1.png").read_bytes()
        result = builder.prepare(SPEC, self.art)
        self.assertEqual(result["created"], [])
        self.assertEqual((self.art / "frightened_frame-1.png").read_bytes(), edited)


if __name__ == "__main__":
    unittest.main()
