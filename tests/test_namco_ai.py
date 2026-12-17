"""Prompt 0032: reference tests derived from the original Pac-Man Z80 program, the Baby
Pac-Man adaptation, and the AI build layout."""

import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools/ai")]
import baby_namco as baby  # noqa: E402
import namco_reference as n  # noqa: E402

PLAYER = (0x30, 0x30)  # (row, column) tile bytes; columns grow to the left


def everywhere(_tile):
    return True


class NamcoTargets(unittest.TestCase):
    def chase(self, vector, blinky=(0x30, 0x30), clyde=(0x20, 0x20)):
        return n.targets(PLAYER, vector, blinky, clyde, chase=True)

    def test_blinky_targets_the_player_and_scatters_unless_elroy(self):
        self.assertEqual(self.chase(n.VECTORS[n.UP])["blinky"], PLAYER)
        self.assertEqual(n.targets(PLAYER, n.VECTORS[n.UP], PLAYER, PLAYER, chase=False)["blinky"], (0x1D, 0x22))
        self.assertEqual(n.targets(PLAYER, n.VECTORS[n.UP], PLAYER, PLAYER, chase=False, elroy=True)["blinky"], PLAYER)

    def test_pinky_four_ahead_in_each_direction_with_the_up_error(self):
        expected = {n.RIGHT: (0x30, 0x2C), n.DOWN: (0x34, 0x30), n.LEFT: (0x30, 0x34),
                    n.UP: (0x2C, 0x34)}  # facing up: four up and four left
        for direction, target in expected.items():
            self.assertEqual(self.chase(n.VECTORS[direction])["pinky"], target, direction)

    def test_inky_doubles_two_ahead_minus_blinky_with_the_up_error(self):
        blinky = (0x28, 0x2A)
        two_up = (0x2E, 0x32)  # two up and two left
        self.assertEqual(self.chase(n.VECTORS[n.UP], blinky)["inky"],
                         ((two_up[0] * 2 - blinky[0]) & 0xFF, (two_up[1] * 2 - blinky[1]) & 0xFF))
        self.assertEqual(self.chase(n.VECTORS[n.RIGHT], blinky)["inky"], (0x38, 0x30 - 4 + 6))

    def test_clyde_threshold_is_eight_tiles(self):
        self.assertEqual(self.chase(n.VECTORS[n.LEFT], clyde=(0x30, 0x38))["clyde"], PLAYER)  # 64: chases
        self.assertEqual(self.chase(n.VECTORS[n.LEFT], clyde=(0x37, 0x31))["clyde"], (0x40, 0x3B))  # 50: retreats
        self.assertEqual(n.targets(PLAYER, (0, 0), PLAYER, (0x20, 0x20), chase=False)["clyde"], (0x40, 0x3B))

    def test_distance_is_unsigned_per_axis_and_sixteen_bits(self):
        self.assertEqual(n.distance((0x10, 0x10), (0x13, 0x0C)), 9 + 16)
        self.assertEqual(n.distance((0x00, 0x00), (0xFF, 0xFF)), (2 * 255 * 255) & 0xFFFF)


class NamcoChoice(unittest.TestCase):
    def test_ties_go_to_the_later_direction_up_left_down_right(self):
        tile = (0x30, 0x30)
        # Moving left; target one up and one left: up and left tie, and up is later.
        self.assertEqual(n.choose(tile, (0x2F, 0x31), n.LEFT, everywhere), n.UP)
        # Moving up with the way up closed; target on this tile: left beats right.
        self.assertEqual(n.choose(tile, tile, n.UP, lambda t: t != (0x2F, 0x30)), n.LEFT)
        # Moving down; target one down and one right: down beats right.
        self.assertEqual(n.choose(tile, (0x31, 0x2F), n.DOWN, everywhere), n.DOWN)

    def test_no_reversal_even_when_nearest(self):
        self.assertNotEqual(n.choose((0x30, 0x30), (0x30, 0x20), n.LEFT, everywhere), n.RIGHT)

    def test_walls_are_skipped(self):
        only_down = lambda t: t == (0x31, 0x30)  # noqa: E731
        self.assertEqual(n.choose((0x30, 0x30), (0x00, 0x00), n.DOWN, only_down), n.DOWN)

    def test_step_reversal_tunnel_and_no_turn_tiles(self):
        args = ((0x30, 0x2F), 0x10, (0x30, 0x30))
        self.assertEqual(n.step(*args, n.LEFT, n.UP, True, (0, 0), everywhere), n.RIGHT)
        self.assertEqual(n.step((0x30, 0x2F), n.NO_TURN_COLOR, (0x30, 0x30), n.LEFT, n.UP, False, (0, 0), everywhere), n.UP)
        self.assertEqual(n.step((0x30, 0x3B), 0x10, (0x30, 0x3C), n.LEFT, n.LEFT, False, (0, 0), everywhere), n.LEFT)


class BabyAdaptation(unittest.TestCase):
    def ram(self, player_dir, player=(100, 120), binky=(60, 80), sly=(140, 160), phase=1):
        image = bytearray(0x50)
        image[0x04], (image[0x06], image[0x07]) = player_dir, player
        image[0x17], image[0x18] = binky
        image[0x1B], image[0x1C] = sly
        image[0x27] = phase
        return bytes(image)

    def test_tiles_are_signed_portrait_tiles(self):
        self.assertEqual(baby.tile(184, 24), (0, 0))
        self.assertEqual(baby.tile(185, 23), (-1, -1))
        self.assertEqual(baby.tile(0, 255), (23, 28))
        for col in range(-12, 40):
            for row in range(-8, 40):
                self.assertEqual(baby.decode(baby.encode(col, row)), (col, row))

    def test_targets_follow_namco_including_up_error_and_off_maze(self):
        player = baby.tile(100, 120)
        up = baby.targets(self.ram(0x80), True)
        self.assertEqual(up[2], (player[0] - 4, player[1] - 4))      # Pippy: four up, four left
        right = baby.targets(self.ram(0x10), True)
        self.assertEqual(right[2], (player[0] + 4, player[1]))
        self.assertEqual(right[0], player)                           # Binky
        binky = baby.tile(60, 80)
        two = (player[0] + 2, player[1])
        self.assertEqual(right[3], (2 * two[0] - binky[0], 2 * two[1] - binky[1]))  # Dinky, not clamped
        scatter = baby.targets(self.ram(0x10, phase=0), False)
        self.assertEqual(scatter, baby.SCATTER)
        self.assertEqual(scatter[0][1], -3)                          # off the maze

    def test_sly_retreats_inside_eight_tiles(self):
        far = baby.targets(self.ram(0x10, player=(100, 120), sly=(100, 184)), True)
        near = baby.targets(self.ram(0x10, player=(100, 120), sly=(100, 176)), True)
        self.assertEqual(far[1], baby.tile(100, 120))   # 8 tiles: 64, chases
        self.assertEqual(near[1], baby.SCATTER[1])      # 7 tiles: 49, retreats

    def test_decide_uses_route_entries_order_and_no_reversal(self):
        record = bytes([0, 0, 11, 12, 13, 14, 0, 0, 0, 0])  # exits $80, $40, $10, $20 at the low end
        y, x = 100, 120
        col, row = baby.tile(y, x)
        # Target equally far up and to the left: up ($80) is later in Namco order and wins.
        self.assertEqual(baby.decide(record, 0, y, x, 0x40 ^ 0xC0, (col - 1, row - 1)), (11, 0x80))
        # Moving right ($10): the way back left ($20) is never taken while another way is open.
        self.assertEqual(baby.decide(record, 0, y, x, 0x10, (col - 9, row))[1] != 0x20, True)
        dead = bytes([0, 0, 0, 0, 0, 14, 0, 0, 0, 0])  # only $20 open while moving $10: reverse
        self.assertEqual(baby.decide(dead, 0, y, x, 0x10, (col, row)), (14, 0x20))

    def test_schedule_limits_match_pac_man_tables(self):
        self.assertEqual(baby.limit_frames(1), [420, 1620, 2040, 3240, 3540, 4740, 5040])
        self.assertEqual(baby.limit_frames(3), [420, 1620, 2040, 3240, 3540])
        self.assertEqual(baby.limit_frames(9), [300, 1500, 1800, 3000, 3300])


class BuildLayout(unittest.TestCase):
    def test_blocks_fit_and_stay_inside_declared_areas(self):
        import build_namco_ai as builder
        spec = json.loads(builder.SPEC.read_text())
        data, placed, _ = builder.layout(spec, builder.source_text(spec))
        areas = [(int(s["start"], 16), int(s["end"], 16) + 1) for s in spec["stubs"] + spec["eyes_stubs"]]
        hook = int(spec["hook"]["address"], 16)
        for address in data:
            self.assertTrue(any(a <= address < b for a, b in areas) or hook <= address < hook + 5, hex(address))
        self.assertEqual(spec["free"], [])

    def test_assembly_constants_match_the_reference(self):
        source = (ROOT / "specs/ai/0032_namco_ai.asm").read_text()
        self.assertIn("SCATTER fcb   SC0C,SC0R,SC1C,SC1R,SC2C,SC2R,SC3C,SC3R", source)
        for name, slots in (("0032_namco_ai.json", baby.PERSONALITY), ("0034_namco_house_order.json", baby.HOUSE_ORDER)):
            d = json.loads((ROOT / "specs/ai" / name).read_text())["defines"]
            symbol = {"clyde": "G_SLY", "pinky": "G_PIP", "inky": "G_DIN"}
            for g, personality in slots.items():
                if g:
                    self.assertEqual(d[symbol[personality]], g, name)
                self.assertEqual((d[f"SC{g}C"], d[f"SC{g}R"]), baby.CORNER[personality], name)
        self.assertIn("LIMITS  fcb   7,27,34,54,59,79,84,0", source)
        self.assertIn("fcb   5,25,30,50,55,0", source)


class HouseOrder(unittest.TestCase):
    """Follow-up to Prompt 0034: Bally releases slots 0, 1, 2, 3 in turn, so the slots carry
    Pac-Man's order Blinky, Pinky, Inky, Clyde, each with its 0026 color."""

    def test_slots_and_colors(self):
        spec = json.loads((ROOT / "specs/ai/0034_namco_house_order.json").read_text())
        colors = {"blinky": "0x08", "clyde": "0x0A", "pinky": "0x0D", "inky": "0x07"}
        for g, personality in baby.HOUSE_ORDER.items():
            slot = spec["slot_colors"][str(g)]
            self.assertEqual(slot["name"], baby.NAME[personality])
            self.assertEqual(slot["color"], colors[personality])

    def test_sly_in_slot_three_retreats_from_his_own_position(self):
        ram = bytearray(0x40)
        ram[0x04], ram[0x06], ram[0x07] = 0x10, 100, 120
        ram[0x23], ram[0x24] = 100, 176          # slot 3: 7 tiles away, retreats
        ram[0x1B], ram[0x1C] = 100, 248          # slot 1 far away: must not matter
        found = baby.targets(bytes(ram), True, baby.HOUSE_ORDER)
        self.assertEqual(found[3], baby.CORNER["clyde"])
        self.assertEqual(found[1], baby.targets(bytes(ram), True)[2])  # Pinky's target, now slot 1

    def test_slots_are_read_from_the_build_listing(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(baby.slots_for_build(Path(folder)), baby.PERSONALITY)
            (Path(folder) / "namco_ai.lst").write_text("  G_SLY    equ   3\n  G_PIP    equ   1\n  G_DIN    equ   2\n")
            self.assertEqual(baby.slots_for_build(Path(folder)), baby.HOUSE_ORDER)


if __name__ == "__main__":
    unittest.main()
