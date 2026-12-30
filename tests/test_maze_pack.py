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


class EyesDisplay(unittest.TestCase):
    def test_step_2_changes_only_hooks_code_and_checksums(self):
        import build_eyes
        import build_ghost_artwork as artwork
        images = {}
        for name in ("eyes_01.json", "eyes_02.json"):
            spec = json.loads((ROOT / "specs/graphics" / name).read_text())
            original, changes, report, listing = build_eyes.declared(spec)
            images[name] = (artwork.declared_image(spec, original, changes), report, listing)
        one, two = images["eyes_01.json"][0], images["eyes_02.json"][0]
        report, listing = images["eyes_02.json"][1:]
        end = int(report["loader_and_table"]["end"].lstrip("$"), 16)
        allowed = {0xA000, 0xC000, 0xE000} | set(range(0xBB25, 0xBB28)) | set(range(0xFC22, 0xFC25)) | set(range(0xD176, end + 1))
        differing = {0x8000 + i for i, (a, b) in enumerate(zip(one, two)) if a != b}
        self.assertTrue(differing and differing <= allowed, sorted(f"{a:04X}" for a in differing - allowed))
        import re
        labels = {m.group(2): int(m.group(1), 16) for m in
                  (re.match(r"^([0-9A-F]{4}) .*\]\s+(ESEL|ECOL)\s", line) for line in listing.splitlines()) if m}
        self.assertEqual(two[0xBB25 - 0x8000:0xBB28 - 0x8000], bytes([0x7E]) + labels["ESEL"].to_bytes(2, "big"))
        self.assertEqual(two[0xFC22 - 0x8000:0xFC25 - 0x8000], bytes([0x7E]) + labels["ECOL"].to_bytes(2, "big"))

    def test_step_3_adds_only_the_planner_hooks(self):
        import re
        import build_eyes
        import build_ghost_artwork as artwork
        images = {}
        for name in ("eyes_02.json", "eyes_03.json"):
            spec = json.loads((ROOT / "specs/graphics" / name).read_text())
            original, changes, report, listing = build_eyes.declared(spec)
            images[name] = (artwork.declared_image(spec, original, changes), report, listing)
        two, (three, report, listing) = images["eyes_02.json"][0], images["eyes_03.json"]
        end = int(report["loader_and_table"]["end"].lstrip("$"), 16)
        allowed = ({0x8000, 0xA000, 0xC000, 0xE000} | set(range(0xBB25, 0xBB28)) | set(range(0xFC22, 0xFC25))
                   | set(range(0xAA81, 0xAA84)) | set(range(0xAC38, 0xAC3C)) | set(range(0xD176, end + 1))
                   | set(range(0x9043, 0x9049)) | set(range(0x9051, 0x9055)))
        original = build_eyes.base_image(json.loads((ROOT / "specs/graphics/eyes_03.json").read_text()))[3]
        self.assertEqual(three[0x9051 - 0x8000:0x9055 - 0x8000], original[0x9051 - 0x8000:0x9055 - 0x8000])
        differing = {0x8000 + i for i, (a, b) in enumerate(zip(two, three)) if a != b}
        self.assertTrue(differing <= allowed, sorted(f"{a:04X}" for a in differing - allowed))
        labels = {m.group(2): int(m.group(1), 16) for m in
                  (re.match(r"^([0-9A-F]{4}) .*\]\s+(EFRAME|NCHECK)\s", line) for line in listing.splitlines()) if m}
        self.assertEqual(three[0xAA81 - 0x8000:0xAA84 - 0x8000], bytes([0xBD]) + labels["EFRAME"].to_bytes(2, "big"))
        self.assertEqual(three[0xAC38 - 0x8000:0xAC3B - 0x8000], bytes([0x7E]) + labels["NCHECK"].to_bytes(2, "big"))
        self.assertEqual(set(report["decision_entries"]), {"NCHECK", "PTIME", "NHIT"})

    def test_step_4_changes_only_code_and_carries_the_left_eyes(self):
        import re
        import build_eyes
        import build_ghost_artwork as artwork
        images = {}
        for name in ("eyes_03.json", "eyes_04.json"):
            spec = json.loads((ROOT / "specs/graphics" / name).read_text())
            original, changes, report, listing = build_eyes.declared(spec)
            images[name] = (artwork.declared_image(spec, original, changes), report, listing)
        three, (four, report, listing) = images["eyes_03.json"][0], images["eyes_04.json"]
        end = int(report["loader_and_table"]["end"].lstrip("$"), 16)
        allowed = ({0x8000, 0xA000, 0xC000, 0xE000} | set(range(0xBB25, 0xBB28)) | set(range(0xFC22, 0xFC25))
                   | set(range(0xAA81, 0xAA84)) | set(range(0xAC38, 0xAC3C)) | set(range(0x9043, 0x9046))
                   | set(range(0xD176, end + 1)))
        differing = {0x8000 + i for i, (a, b) in enumerate(zip(three, four)) if a != b}
        self.assertTrue(differing <= allowed, sorted(f"{a:04X}" for a in differing - allowed))
        self.assertIn("$5C", report["slots"])
        at = next(int(m.group(1), 16) for m in (re.match(r"^([0-9A-F]{4})\s+\(.*\):\d+\s+ELEFT\s*$", line)
                                                 for line in listing.splitlines()) if m)
        self.assertEqual(four[at - 0x8000:at - 0x8000 + 32].hex(), report["slots"]["$5C"])

    def test_step_5_adds_only_the_display_hooks_and_the_eyes_fit_the_bodies(self):
        import re
        import build_eyes
        import build_ghost_artwork as artwork
        images = {}
        for name in ("eyes_04.json", "eyes_05.json"):
            spec = json.loads((ROOT / "specs/graphics" / name).read_text())
            original, changes, report, listing = build_eyes.declared(spec)
            images[name] = (artwork.declared_image(spec, original, changes), report, listing)
        four, (five, report, listing) = images["eyes_04.json"][0], images["eyes_05.json"]
        end = int(report["loader_and_table"]["end"].lstrip("$"), 16)
        hooks = {0xA03D: "FENTRY", 0xBC5B: "FREAD", 0xBC66: "FWRITE"}
        allowed = ({0x8000, 0xA000, 0xC000, 0xE000} | set(range(0xBB25, 0xBB28)) | set(range(0xFC22, 0xFC25))
                   | set(range(0xAA81, 0xAA84)) | set(range(0xAC38, 0xAC3C)) | set(range(0x9043, 0x9046))
                   | {a for at in hooks for a in range(at, at + 4)} | set(range(0xD176, end + 1)))
        differing = {0x8000 + i for i, (a, b) in enumerate(zip(four, five)) if a != b}
        self.assertTrue(differing <= allowed, sorted(f"{a:04X}" for a in differing - allowed))
        labels = {m.group(2): int(m.group(1), 16) for m in
                  (re.match(r"^([0-9A-F]{4}) .*\]\s+(FENTRY|FREAD|FWRITE|FEOUT)\s", line) for line in listing.splitlines()) if m}
        for at, label in hooks.items():  # JMP to the new code, then a NOP
            self.assertEqual(five[at - 0x8000:at - 0x8000 + 4], bytes([0x7E]) + labels[label].to_bytes(2, "big") + b"\x12")
        self.assertIn("FEOUT", labels)
        rows = {name: build_eyes.portrait_rows(bytes.fromhex(data)) for name, data in report["slots"].items()}
        for body in ("$D0", "$D4"):
            for eyes in ("$5C", "$E8", "$EC", "$F0"):
                overlap = sum(rows[body][y][x] and rows[eyes][y][x] for y in range(16) for x in range(16))
                self.assertEqual(overlap, 0, f"{eyes} overlaps {body}")
        # step 4's eye drawings with only the right eye (portrait columns 9-15) one pixel left
        old = {name: build_eyes.portrait_rows(bytes.fromhex(data))
               for name, data in build_eyes.declared(json.loads((ROOT / "specs/graphics/eyes_04.json").read_text()))[2]["slots"].items()}
        for eyes in ("$5C", "$E8", "$EC", "$F0"):
            moved = [[old[eyes][y][x + 1] if x >= 8 and x < 15 else (old[eyes][y][x] if x < 8 else 0) for x in range(16)]
                     for y in range(16)]
            self.assertEqual(rows[eyes], moved, eyes)

    def test_step_6_changes_only_code_and_never_uses_register_u(self):
        import re
        import build_eyes
        import build_ghost_artwork as artwork
        images = {}
        for name in ("eyes_05.json", "eyes_06.json"):
            spec = json.loads((ROOT / "specs/graphics" / name).read_text())
            original, changes, report, listing = build_eyes.declared(spec)
            images[name] = (artwork.declared_image(spec, original, changes), report, listing)
        five, (six, report, listing) = images["eyes_05.json"][0], images["eyes_06.json"]
        end = int(report["loader_and_table"]["end"].lstrip("$"), 16)
        hooks = {0xA03D: "FENTRY", 0xBC5B: "FREAD", 0xBC66: "FWRITE"}
        allowed = {0x8000, 0xA000, 0xC000, 0xE000} | {a for at in hooks for a in range(at, at + 4)} | set(range(0xD176, end + 1))
        differing = {0x8000 + i for i, (a, b) in enumerate(zip(five, six)) if a != b}
        self.assertTrue(differing <= allowed, sorted(f"{a:04X}" for a in differing - allowed))
        labels = {m.group(2): int(m.group(1), 16) for m in
                  (re.match(r"^([0-9A-F]{4}) .*\]\s+(FENTRY|FREAD|FWRITE|FEOUT|COMPOSE)\s", line) for line in listing.splitlines()) if m}
        for at, label in hooks.items():
            self.assertEqual(six[at - 0x8000:at - 0x8000 + 4], bytes([0x7E]) + labels[label].to_bytes(2, "big") + b"\x12")
        self.assertIn("COMPOSE", labels)
        # The FIRQ handler ($A01F-$A03C) stores through ,U and assumes U = $6000.
        code = [line.split("*")[0] for line in (ROOT / "specs/graphics/eyes_sprites.asm").read_text().splitlines()
                if line.startswith(" ") or (line and line[0].isalpha() and " EQU " not in line)]
        uses = [line for line in code if re.search(r"\b(ldu|leau|stu|pulu|pshu)\b|,u\b|\bu,|,[a-z]*u\b", line.lower().split(";")[0])]
        self.assertEqual(uses, [])

    def test_step_7_adds_only_the_two_copy_hooks_and_uses_u_only_where_the_game_did(self):
        import re
        import build_eyes
        import build_ghost_artwork as artwork
        images = {}
        for name in ("eyes_06.json", "eyes_07.json"):
            spec = json.loads((ROOT / "specs/graphics" / name).read_text())
            original, changes, report, listing = build_eyes.declared(spec)
            images[name] = (artwork.declared_image(spec, original, changes), report, listing)
        six, (seven, report, listing) = images["eyes_06.json"][0], images["eyes_07.json"]
        end = int(report["loader_and_table"]["end"].lstrip("$"), 16)
        hooks = {0xA03D: ("FENTRY", 4), 0xBC5B: ("FREAD", 4), 0xBC66: ("FWRITE", 4),
                 0x948F: ("BCOPY", 8), 0x9821: ("B4COPY", 4)}
        allowed = {0x8000, 0xA000, 0xC000, 0xE000} | {a for at, (_, n) in hooks.items() for a in range(at, at + n)} \
            | set(range(0xD176, end + 1))
        differing = {0x8000 + i for i, (a, b) in enumerate(zip(six, seven)) if a != b}
        self.assertTrue(differing <= allowed, sorted(f"{a:04X}" for a in differing - allowed))
        labels = {m.group(2): int(m.group(1), 16) for m in
                  (re.match(r"^([0-9A-F]{4}) .*\]\s+(\w+)\s", line) for line in listing.splitlines()) if m}
        for at, (label, n) in hooks.items():
            self.assertEqual(seven[at - 0x8000:at - 0x8000 + n],
                             bytes([0x7E]) + labels[label].to_bytes(2, "big") + b"\x12" * (n - 3))
        self.assertIn("CROWDCK", labels)
        # The FIRQ handler ($A01F-$A03C) stores through ,U and assumes U = $6000. The only U is
        # the copy's own replaced LEAX $0108,U, run in the game's main program as before.
        code = [line.split("*")[0] for line in (ROOT / "specs/graphics/eyes_swap.asm").read_text().splitlines()
                if line.startswith(" ") or (line and line[0].isalpha() and " EQU " not in line)]
        fields = [(line.split() if line[0].isspace() else line.split()[1:])[:2] for line in code if line.strip()]
        uses = [f for f in fields if re.search(r"^(ldu|leau|stu|pulu|pshu)$", f[0].lower())
                or (len(f) > 1 and re.search(r",u\b|\bu,|,[a-z]*u\b|^u$", f[1].lower()))]
        self.assertEqual(uses, [["leax", "$0108,u"]])

    def test_step_8_changes_only_code_and_keeps_step_7s_hooks(self):
        import re
        import build_eyes
        import build_ghost_artwork as artwork
        images = {}
        for name in ("eyes_07.json", "eyes_08.json"):
            spec = json.loads((ROOT / "specs/graphics" / name).read_text())
            original, changes, report, listing = build_eyes.declared(spec)
            images[name] = (artwork.declared_image(spec, original, changes), report, listing)
        seven, (eight, report, listing) = images["eyes_07.json"][0], images["eyes_08.json"]
        # step 8's code is shorter: both code areas are allowed to differ
        end = max(int(images[n][1]["loader_and_table"]["end"].lstrip("$"), 16) for n in images)
        hooks = {0xA03D: ("FENTRY", 4), 0xBC5B: ("FREAD", 4), 0xBC66: ("FWRITE", 4),
                 0x948F: ("BCOPY", 8), 0x9821: ("B4COPY", 4)}
        allowed = {0x8000, 0xA000, 0xC000, 0xE000} | {a for at, (_, n) in hooks.items() for a in range(at, at + n)} \
            | set(range(0xD176, end + 1))
        differing = {0x8000 + i for i, (a, b) in enumerate(zip(seven, eight)) if a != b}
        self.assertTrue(differing <= allowed, sorted(f"{a:04X}" for a in differing - allowed))
        labels = {m.group(2): int(m.group(1), 16) for m in
                  (re.match(r"^([0-9A-F]{4}) .*\]\s+(\w+)\s", line) for line in listing.splitlines()) if m}
        for at, (label, n) in hooks.items():
            self.assertEqual(eight[at - 0x8000:at - 0x8000 + n],
                             bytes([0x7E]) + labels[label].to_bytes(2, "big") + b"\x12" * (n - 3))
        self.assertIn("PUTROT", labels)
        self.assertNotIn("CROWDCK", labels)
        code = [line.split("*")[0] for line in (ROOT / "specs/graphics/eyes_rotate.asm").read_text().splitlines()
                if line.startswith(" ") or (line and line[0].isalpha() and " EQU " not in line)]
        fields = [(line.split() if line[0].isspace() else line.split()[1:])[:2] for line in code if line.strip()]
        uses = [f for f in fields if re.search(r"^(ldu|leau|stu|pulu|pshu)$", f[0].lower())
                or (len(f) > 1 and re.search(r",u\b|\bu,|,[a-z]*u\b|^u$", f[1].lower()))]
        self.assertEqual(uses, [["leax", "$0108,u"]])


    def test_dx_build_changes_only_its_hooks_the_logo_and_code(self):
        import build_eyes
        import build_ghost_artwork as artwork
        images = {}
        for name in ("eyes_08.json", "dx_01.json"):
            spec = json.loads((ROOT / "specs/graphics" / name).read_text())
            original, changes, report, listing = build_eyes.declared(spec)
            images[name] = (artwork.declared_image(spec, original, changes), report)
        eight, (dx, report) = images["eyes_08.json"][0], images["dx_01.json"]
        end = max(int(images[n][1]["loader_and_table"]["end"].lstrip("$"), 16) for n in images)
        logo = {0xFE76: 0xFE, 0xFE77: 0xFE, 0xFE78: 0xFE, 0xFE7E: 0xE8, 0xFE7F: 0xE8, 0xFE80: 0x08, 0xFE8F: 0xFE,
                0xFE93: 0xFE, 0xFE97: 0xE8, 0xFE98: 0x58, 0xFE99: 0xB8, 0xFE9A: 0x58, 0xFE9B: 0xE8, 0xFE9D: 0x18}
        allowed = {0x8000, 0xA000, 0xC000, 0xE000} | set(logo) | set(range(0x81CE, 0x81D3)) | set(range(0xA041, 0xA045)) \
            | set(range(0xD176, end + 1))
        differing = {0x8000 + i for i, (a, b) in enumerate(zip(eight, dx)) if a != b}
        self.assertTrue(differing <= allowed, sorted(f"{a:04X}" for a in differing - allowed))
        self.assertTrue(set(logo) <= differing)
        for at, value in logo.items():
            self.assertEqual(dx[at - 0x8000], value)


    def test_menu_build_changes_only_the_f1_entry_and_code(self):
        import build_eyes
        import build_ghost_artwork as artwork
        images = {}
        for name in ("dx_01.json", "dx_02.json"):
            spec = json.loads((ROOT / "specs/graphics" / name).read_text())
            original, changes, report, listing = build_eyes.declared(spec)
            images[name] = (artwork.declared_image(spec, original, changes), report, listing)
        one, (two, report, listing) = images["dx_01.json"][0], images["dx_02.json"]
        end = max(int(images[n][1]["loader_and_table"]["end"].lstrip("$"), 16) for n in images)
        allowed = {0x8000, 0xA000, 0xC000, 0xE000, 0x8690, 0x8691} | set(range(0xD176, end + 1))
        differing = {0x8000 + i for i, (a, b) in enumerate(zip(one, two)) if a != b}
        self.assertTrue(differing <= allowed, sorted(f"{a:04X}" for a in differing - allowed))
        import re
        menu = int(re.search(r"^([0-9A-F]{4}) .*\]\s+MENU\s", listing, re.M).group(1), 16)
        self.assertEqual(two[0x8690 - 0x8000:0x8692 - 0x8000], menu.to_bytes(2, "big"))

    def test_names_build_changes_only_the_attract_hooks_and_code(self):
        import re
        import build_eyes
        import build_ghost_artwork as artwork
        images = {}
        for name in ("dx_02.json", "dx_03.json"):
            spec = json.loads((ROOT / "specs/graphics" / name).read_text())
            original, changes, report, listing = build_eyes.declared(spec)
            images[name] = (artwork.declared_image(spec, original, changes), report, listing)
        two, (three, report, listing) = images["dx_02.json"][0], images["dx_03.json"]
        end = max(int(images[n][1]["loader_and_table"]["end"].lstrip("$"), 16) for n in images)
        hooks = {0x82DE, 0x82DF, 0x82E4, 0x82F2, 0x82F3, 0x890C, 0x8910}
        allowed = {0x8000, 0xA000, 0xC000, 0xE000} | hooks | set(range(0xD176, end + 1))
        differing = {0x8000 + i for i, (a, b) in enumerate(zip(two, three)) if a != b}
        self.assertTrue(differing <= allowed, sorted(f"{a:04X}" for a in differing - allowed))

        def at(label):
            return int(re.search(rf"^([0-9A-F]{{4}}) .*:\d+(?: \[\d+\])?\s+{label}\s", listing, re.M).group(1), 16)

        rom = lambda a, n: three[a - 0x8000:a - 0x8000 + n]
        self.assertEqual(rom(0x82DD, 3), bytes([0x8E]) + at("NTABLE").to_bytes(2, "big"))
        self.assertEqual(rom(0x82E3, 2), bytes([0x81, 5]))
        self.assertEqual(rom(0x82F1, 3), bytes([0xBD]) + at("NPOST").to_bytes(2, "big"))
        self.assertEqual(rom(0x890B, 2), bytes([0x81, 5]))
        self.assertEqual(rom(0x890F, 2), bytes([0x86, 4]))
        table = rom(at("NTABLE"), 12)
        self.assertEqual([int.from_bytes(table[i:i + 2], "big") for i in range(0, 12, 2)],
                         [0x83EB, 0x8369, 0x847A, at("NAMES"), at("NPIN1"), at("NPIN2")])


    def test_energizer_fix_changes_only_the_hide_loop_and_code(self):
        import build_eyes
        import build_ghost_artwork as artwork
        images = {}
        for name in ("dx_03.json", "dx_04.json"):
            spec = json.loads((ROOT / "specs/graphics" / name).read_text())
            original, changes, report, listing = build_eyes.declared(spec)
            images[name] = (artwork.declared_image(spec, original, changes), report, listing)
        three, (four, report, listing) = images["dx_03.json"][0], images["dx_04.json"]
        end = max(int(images[n][1]["loader_and_table"]["end"].lstrip("$"), 16) for n in images)
        allowed = {0x8000, 0xA000, 0xC000, 0xE000} | set(range(0x935C, 0x9368)) | set(range(0xD176, end + 1))
        differing = {0x8000 + i for i, (a, b) in enumerate(zip(three, four)) if a != b}
        self.assertTrue(differing <= allowed, sorted(f"{a:04X}" for a in differing - allowed))
        import re
        hide = int(re.search(r"^([0-9A-F]{4}) .*:\d+(?: \[\d+\])?\s+NHIDE\s", listing, re.M).group(1), 16)
        self.assertEqual(four[0x935C - 0x8000:0x935F - 0x8000], bytes([0x7E]) + hide.to_bytes(2, "big"))
        code = four[hide - 0x8000:hide - 0x8000 + 4]
        self.assertEqual(code, bytes.fromhex("34011a10"))  # PSHS CC / ORCC #$10

    def test_video_only_build_changes_only_its_hooks_and_code(self):
        import build_eyes
        import build_ghost_artwork as artwork
        images = {}
        for name in ("dx_04.json", "dx_05.json"):
            spec = json.loads((ROOT / "specs/graphics" / name).read_text())
            original, changes, report, listing = build_eyes.declared(spec)
            images[name] = (artwork.declared_image(spec, original, changes), report, listing)
        four, (five, report, listing) = images["dx_04.json"][0], images["dx_05.json"]
        end = max(int(images[n][1]["loader_and_table"]["end"].lstrip("$"), 16) for n in images)
        hooks = set()
        for at in (0x8715, 0x8836, 0x92D1, 0x9075, 0x92B8):
            hooks |= set(range(at, at + 3))
        # earlier hooks whose targets moved with the code: NTABLE, NPOST, NHIDE
        moved = {0x82DE: "NTABLE", 0x82F2: "NPOST", 0x935D: "NHIDE"}
        allowed = {0x8000, 0xA000, 0xC000, 0xE000, 0x8690, 0x8691} | hooks | set(range(0xD176, end + 1)) \
            | {a + k for a in moved for k in (0, 1)}
        differing = {0x8000 + i for i, (a, b) in enumerate(zip(four, five)) if a != b}
        self.assertTrue(differing <= allowed, sorted(f"{a:04X}" for a in differing - allowed))
        import re
        for at, label in moved.items():
            target = int(re.search(rf"^([0-9A-F]{{4}}) .*:\d+(?: \[\d+\])?\s+{label}\s", listing, re.M).group(1), 16)
            self.assertEqual(five[at - 0x8000:at - 0x8000 + 2], target.to_bytes(2, "big"))
        for at in (0x8715, 0x8836, 0x92D1, 0x9075, 0x92B8):
            self.assertEqual(five[at - 0x8000], 0xBD, f"{at:04X} is a JSR")

    def test_video_only_2_changes_only_its_hooks_and_code(self):
        import build_eyes
        import build_ghost_artwork as artwork
        images = {}
        for name in ("dx_05.json", "dx_06.json"):
            spec = json.loads((ROOT / "specs/graphics" / name).read_text())
            original, changes, report, listing = build_eyes.declared(spec)
            images[name] = (artwork.declared_image(spec, original, changes), report, listing)
        five, (six, report, listing) = images["dx_05.json"][0], images["dx_06.json"]
        end = max(int(images[n][1]["loader_and_table"]["end"].lstrip("$"), 16) for n in images)
        jsrs = (0x8715, 0x92B8, 0x8836, 0x92D1, 0x9075, 0x93C8, 0x9501, 0x86D9)
        allowed = {0x8000, 0xA000, 0xC000, 0xE000, 0x8690, 0x8691, 0x82DE, 0x82DF, 0x82F2, 0x82F3, 0x935D, 0x935E} \
            | {a + k for a in jsrs for k in range(3)} | set(range(0xD176, end + 1))
        differing = {0x8000 + i for i, (a, b) in enumerate(zip(five, six)) if a != b}
        self.assertTrue(differing <= allowed, sorted(f"{a:04X}" for a in differing - allowed))
        for at in jsrs:
            self.assertEqual(six[at - 0x8000], 0xBD, f"{at:04X} is a JSR")

    def test_level_build_changes_only_its_hooks_and_code(self):
        import build_eyes
        import build_ghost_artwork as artwork
        images = {}
        for name in ("dx_06.json", "dx_07.json"):
            spec = json.loads((ROOT / "specs/graphics" / name).read_text())
            original, changes, report, listing = build_eyes.declared(spec)
            images[name] = (artwork.declared_image(spec, original, changes), report, listing)
        six, (seven, report, listing) = images["dx_06.json"][0], images["dx_07.json"]
        end = max(int(images[n][1]["loader_and_table"]["end"].lstrip("$"), 16) for n in images)
        jsrs = (0x8715, 0x92B8, 0x8836, 0x92D1, 0x9075, 0x93C8, 0x9501, 0x86D9)
        allowed = {0x8000, 0xA000, 0xC000, 0xE000, 0x8690, 0x8691, 0x82DE, 0x82DF, 0x82F2, 0x82F3, 0x935D, 0x935E} \
            | {a + k for a in jsrs for k in (1, 2)} | set(range(0x889D, 0x88A1)) | set(range(0xD176, end + 1))
        differing = {0x8000 + i for i, (a, b) in enumerate(zip(six, seven)) if a != b}
        self.assertTrue(differing <= allowed, sorted(f"{a:04X}" for a in differing - allowed))
        self.assertEqual(seven[0x889D - 0x8000], 0xBD)
        self.assertEqual(seven[0x88A0 - 0x8000], 0x12)  # NOP after the JSR

    def test_two_player_menu_build_points_both_starts_at_the_menu(self):
        import re
        import build_eyes
        import build_ghost_artwork as artwork
        images = {}
        for name in ("dx_07.json", "dx_08.json"):
            spec = json.loads((ROOT / "specs/graphics" / name).read_text())
            original, changes, report, listing = build_eyes.declared(spec)
            images[name] = (artwork.declared_image(spec, original, changes), report, listing)
        seven, (eight, report, listing) = images["dx_07.json"][0], images["dx_08.json"]
        end = max(int(images[n][1]["loader_and_table"]["end"].lstrip("$"), 16) for n in images)
        jsrs = (0x8715, 0x92B8, 0x8836, 0x92D1, 0x9075, 0x93C8, 0x9501, 0x86D9, 0x889D)
        allowed = {0x8000, 0xA000, 0xC000, 0xE000, 0x8690, 0x8691, 0x8692, 0x8693, 0x82DE, 0x82DF, 0x82F2, 0x82F3,
                   0x935D, 0x935E} | {a + k for a in jsrs for k in (1, 2)} | set(range(0xD176, end + 1))
        differing = {0x8000 + i for i, (a, b) in enumerate(zip(seven, eight)) if a != b}
        self.assertTrue(differing <= allowed, sorted(f"{a:04X}" for a in differing - allowed))

        def at(label):
            return int(re.search(rf"^([0-9A-F]{{4}}) .*:\d+(?: \[\d+\])?\s+{label}\s", listing, re.M).group(1), 16)

        self.assertEqual(eight[0x8690 - 0x8000:0x8692 - 0x8000], at("MENU1").to_bytes(2, "big"))
        self.assertEqual(eight[0x8692 - 0x8000:0x8694 - 0x8000], at("MENU2").to_bytes(2, "big"))

    def test_level_cleanup_build_changes_only_its_hook_and_code(self):
        import build_eyes
        import build_ghost_artwork as artwork
        images = {}
        for name in ("dx_08.json", "dx_09.json"):
            spec = json.loads((ROOT / "specs/graphics" / name).read_text())
            original, changes, report, listing = build_eyes.declared(spec)
            images[name] = (artwork.declared_image(spec, original, changes), report, listing)
        eight, (nine, report, listing) = images["dx_08.json"][0], images["dx_09.json"]
        end = max(int(images[n][1]["loader_and_table"]["end"].lstrip("$"), 16) for n in images)
        jsrs = (0x8715, 0x92B8, 0x8836, 0x92D1, 0x9075, 0x93C8, 0x9501, 0x86D9, 0x889D)
        allowed = {0x8000, 0xA000, 0xC000, 0xE000, 0x8690, 0x8691, 0x8692, 0x8693, 0x82DE, 0x82DF, 0x82F2, 0x82F3,
                   0x935D, 0x935E, 0x87B4, 0x87B5} | {a + k for a in jsrs for k in (1, 2)} | set(range(0xD176, end + 1))
        differing = {0x8000 + i for i, (a, b) in enumerate(zip(eight, nine)) if a != b}
        self.assertTrue(differing <= allowed, sorted(f"{a:04X}" for a in differing - allowed))
        self.assertEqual(nine[0x87B3 - 0x8000], 0x7E)

    def _dx_images(self, names):
        import build_eyes
        import build_ghost_artwork as artwork
        images = {}
        for name in names:
            spec = json.loads((ROOT / "specs/graphics" / name).read_text())
            original, changes, report, listing = build_eyes.declared(spec)
            images[name] = (artwork.declared_image(spec, original, changes), report, listing)
        return images

    def test_normal_menu_build_changes_only_code_and_says_normal(self):
        images = self._dx_images(("dx_09.json", "dx_10.json"))
        nine, (ten, report, listing) = images["dx_09.json"][0], images["dx_10.json"]
        end = max(int(images[n][1]["loader_and_table"]["end"].lstrip("$"), 16) for n in images)
        allowed = {0x8000, 0xA000, 0xC000, 0xE000, 0x8690, 0x8691, 0x8692, 0x8693, 0x87B4, 0x87B5,
                   0x82DE, 0x82DF, 0x82F2, 0x82F3, 0x935D, 0x935E, 0x889E, 0x889F, 0x86DA, 0x86DB, 0x9502, 0x9503, 0x93C9, 0x93CA, 0x9076, 0x9077,
                   0x92D2, 0x92D3, 0x8837, 0x8838, 0x92B9, 0x92BA, 0x8716, 0x8717} | set(range(0xD176, end + 1))
        differing = {0x8000 + i for i, (a, b) in enumerate(zip(nine, ten)) if a != b}
        self.assertTrue(differing <= allowed, sorted(f"{a:04X}" for a in differing - allowed))
        self.assertIn(b"\x06NORMAL", ten)
        self.assertNotIn(b"\x03PRO", ten)

    def test_stealth_build_adds_only_its_two_hooks_and_has_no_start_menu(self):
        import re
        images = self._dx_images(("dx_09.json", "dx_11.json"))
        nine, (stealth, report, listing) = images["dx_09.json"][0], images["dx_11.json"]
        end = max(int(images[n][1]["loader_and_table"]["end"].lstrip("$"), 16) for n in images)
        jsrs = (0x8715, 0x92B8, 0x8836, 0x92D1, 0x9075, 0x93C8, 0x9501, 0x86D9, 0x889D, 0x87B3)
        allowed = ({0x8000, 0xA000, 0xC000, 0xE000, 0x8690, 0x8691, 0x8692, 0x8693,
                    0x82DE, 0x82DF, 0x82F2, 0x82F3, 0x935D, 0x935E}
                   | {a + k for a in jsrs for k in (1, 2)}
                   | set(range(0xA0F1, 0xA0F4)) | set(range(0x829E, 0x82A1)) | set(range(0xD176, end + 1)))
        differing = {0x8000 + i for i, (a, b) in enumerate(zip(nine, stealth)) if a != b}
        self.assertTrue(differing <= allowed, sorted(f"{a:04X}" for a in differing - allowed))

        def at(label):
            return int(re.search(rf"^([0-9A-F]{{4}}) .*:\d+(?: \[\d+\])?\s+{label}\s", listing, re.M).group(1), 16)

        self.assertEqual(stealth[0x8690 - 0x8000:0x8692 - 0x8000], at("SGAME1").to_bytes(2, "big"))
        self.assertEqual(stealth[0x8692 - 0x8000:0x8694 - 0x8000], at("SGAME2").to_bytes(2, "big"))
        self.assertEqual(stealth[0xA0F1 - 0x8000:0xA0F4 - 0x8000], b"\xbd" + at("SJOY").to_bytes(2, "big"))
        self.assertEqual(stealth[0x829E - 0x8000:0x82A1 - 0x8000], b"\xbd" + at("SCHECK").to_bytes(2, "big"))
        code = at("SCODE") - 0x8000
        self.assertEqual(stealth[code:code + 8], bytes([0x80, 0x80, 0x40, 0x40, 0x20, 0x10, 0x20, 0x10]))
        self.assertIn(b"\x12PUSH RIGHT TO SAVE", stealth)
        self.assertIsNone(re.search(r"\sMENU1\s", listing))  # the start-up menu is not in this build

    def test_pacscalator_fix_adds_only_its_hook_and_code(self):
        import re
        for before, after in (("dx_10.json", "dx_12.json"), ("dx_11.json", "dx_13.json")):
            images = self._dx_images((before, after))
            old, (new, report, listing) = images[before][0], images[after]
            end = max(int(images[n][1]["loader_and_table"]["end"].lstrip("$"), 16) for n in images)
            # every hook pointing into the code area may move; the fix adds only $911A
            pointers = set()
            spec = json.loads((ROOT / "specs/graphics" / after).read_text())
            for hook in spec["hooks"]:
                at = int(hook["address"], 16)
                pointers |= set(range(at, at + len(hook["original_hex"]) // 2))
            allowed = {0x8000, 0xA000, 0xC000, 0xE000} | pointers | set(range(0xD176, end + 1))
            differing = {0x8000 + i for i, (a, b) in enumerate(zip(old, new)) if a != b}
            self.assertTrue(differing <= allowed, (after, sorted(f"{a:04X}" for a in differing - allowed)))
            at = int(re.search(r"^([0-9A-F]{4}) .*:\d+(?: \[\d+\])?\s+SCALW\s", listing, re.M).group(1), 16)
            self.assertEqual(new[0x911A - 0x8000:0x911D - 0x8000], b"\xbd" + at.to_bytes(2, "big"))
            self.assertEqual(old[0x911A - 0x8000:0x911D - 0x8000], bytes.fromhex("bd96a4"))

    def test_settings_build_changes_only_its_hooks_and_code(self):
        import re
        images = self._dx_images(("dx_13.json", "dx_14.json"))
        old, (new, report, listing) = images["dx_13.json"][0], images["dx_14.json"]
        end = max(int(images[n][1]["loader_and_table"]["end"].lstrip("$"), 16) for n in images)
        spec = json.loads((ROOT / "specs/graphics/dx_14.json").read_text())
        pointers = set()
        for hook in spec["hooks"]:
            at = int(hook["address"], 16)
            pointers |= set(range(at, at + len(hook["original_hex"]) // 2))
        allowed = {0x8000, 0xA000, 0xC000, 0xE000} | pointers | set(range(0xD176, end + 1))
        differing = {0x8000 + i for i, (a, b) in enumerate(zip(old, new)) if a != b}
        self.assertTrue(differing <= allowed, sorted(f"{a:04X}" for a in differing - allowed))
        self.assertFalse(any(0xE000 <= a < 0x10000 and a != 0xE000 for a in differing), "U12 unchanged but its checksum")

        def label(name):
            return int(re.search(rf"^([0-9A-F]{{4}}) .*:\d+(?: \[\d+\])?\s+{name}\s", listing, re.M).group(1), 16)
        self.assertEqual(new[0x8D57 - 0x8000], 0x61)                       # CMPB #$61
        self.assertEqual(new[0x8D5B - 0x8000], 0x5D)                       # LDB #$5D kept: above $61 is '.'
        self.assertEqual(new[0x8D65 - 0x8000:0x8D68 - 0x8000], b"\xbd" + label("FXSEL").to_bytes(2, "big"))
        self.assertEqual(new[0xA6A4 - 0x8000:0xA6A7 - 0x8000], b"\x7e" + label("SGATE").to_bytes(2, "big"))
        self.assertEqual(new[0xAA81 - 0x8000:0xAA84 - 0x8000], b"\xbd" + label("SFRAME").to_bytes(2, "big"))
        # the extra glyphs in the ROM are the sheet's cells 39-42
        sys.path.insert(0, str(ROOT / "tools/graphics"))
        import font_sheet
        cells = font_sheet.read_sheet(ROOT / "specs/graphics/dx_font.png")
        at = label("FXTAB") - 0x8000
        self.assertEqual(new[at:at + 64], font_sheet.encode(cells)[39 * 16:])
        text = new
        self.assertIn(b"\x13BABY PAC\x61MAN DX 1\x5d2", text)
        for word in (b"\x05FRUIT", b"\x0fVIDEO ONLY MODE", b"\x05SPEED", b"\x09EXIT MENU", b"\x09ENERGIZER"):
            self.assertIn(word, text)
        self.assertNotIn(b"SELECT DIFFICULTY", text)

    def test_generated_extra_glyph_source_matches_the_sheet(self):
        sys.path.insert(0, str(ROOT / "tools/graphics"))
        import font_sheet
        import hashlib
        sheet = ROOT / "specs/graphics/dx_font.png"
        want = font_sheet.extra_asm(font_sheet.read_sheet(sheet), sheet.name, hashlib.sha256(sheet.read_bytes()).hexdigest())
        self.assertEqual((ROOT / "specs/graphics/font_extra_glyphs.asm").read_text(), want,
                         "run: python3 tools/graphics/font_sheet.py extra-asm specs/graphics/dx_font.png specs/graphics/font_extra_glyphs.asm")

if __name__ == "__main__":
    unittest.main()
