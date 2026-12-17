#!/usr/bin/env python3
"""Build a test ROM set with Tighe's maze walls, using the original drawing code.

Reads the layered .ora artwork and never writes to it. Only existing maze data changes:
the half bitmap, the color slots, the side tunnel bars and the color bytes of that maze's
levels. Art the original routines cannot draw is refused, with the pixel positions.
Unchanged art reuses its build; changed art gets the next number.
"""

from __future__ import annotations

import argparse
import io
from datetime import datetime
import json
from pathlib import Path
import sys
from typing import Any
import xml.etree.ElementTree as ElementTree
import zipfile

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baby_maze  # noqa: E402
import build_ghost_artwork as artwork  # noqa: E402
import extract_maze_graphics as export  # noqa: E402
from build_ghost_artwork import BASE, ROOT, ArtworkError, colors, graphics, number, rom_remapper  # noqa: E402

SPEC = ROOT / "specs/graphics/maze_artwork.json"
WIDTH, HEIGHT = export.WIDTH, export.HEIGHT
LIVES = {(x, y) for x in range(72, 120) for y in range(216, 224)}
DOOR, OUTER = 0, 1  # Color slots. Doors share slot 0 with the dots; slots 2 and 3 stay inner walls.
Point = tuple[int, int]


def read_layers(data: bytes, names: tuple[str, ...]) -> list[dict[Point, tuple[int, int, int]]]:
    """Solid pixels of the named layers. Faint eraser traces below half opacity are dropped."""
    result = []
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        root = ElementTree.fromstring(package.read("stack.xml"))
        if (root.get("w"), root.get("h")) != (str(WIDTH), str(HEIGHT)):
            raise ArtworkError(f"the canvas must be {WIDTH}x{HEIGHT}")
        for name in names:
            found = [item for item in root.iter("layer") if item.get("name") == name]
            if len(found) != 1:
                raise ArtworkError(f"expected one layer named {name!r}, found {len(found)}")
            dx, dy = int(found[0].get("x", 0)), int(found[0].get("y", 0))
            with Image.open(io.BytesIO(package.read(found[0].get("src")))) as source:
                rgba = source.convert("RGBA")
            result.append({(x + dx, y + dy): rgba.getpixel((x, y))[:3]
                           for y in range(rgba.height) for x in range(rgba.width)
                           if rgba.getpixel((x, y))[3] >= 128})
    return result


def bar_layer(data: bytes, spec: dict[str, Any]) -> str:
    """Tracked documents call it "Tighe's side-tunnel bars"; working ones keep the guide name."""
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        names = {item.get("name") for item in ElementTree.fromstring(package.read("stack.xml")).iter("layer")}
    found = [name for name in spec["bar_layers"] if name in names]
    if len(found) != 1:
        raise ArtworkError(f"expected one side tunnel bar layer named one of {spec['bar_layers']}")
    return found[0]


def wall_layer(data: bytes, spec: dict[str, Any]) -> str:
    """Tracked documents call it "Tighe's Walls"; a working file may use another listed name."""
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        names = {item.get("name") for item in ElementTree.fromstring(package.read("stack.xml")).iter("layer")}
    found = [name for name in spec.get("wall_layers", [spec["wall_layer"]]) if name in names]
    if len(found) != 1:
        raise ArtworkError(f"expected one wall layer named one of {spec.get('wall_layers', [spec['wall_layer']])}")
    return found[0]


ADDED, REMOVED = "Tighe's added walls", "Tighe's removed walls"


def opaque(image: Image.Image) -> dict[Point, tuple[int, int, int]]:
    rgba = image.convert("RGBA")
    return {(x, y): rgba.getpixel((x, y))[:3] for y in range(rgba.height) for x in range(rgba.width)
            if rgba.getpixel((x, y))[3] >= 128}


def edited_walls(raw: bytes, spec: dict[str, Any], rom: bytes, maze_number: int) -> dict[Point, tuple[int, int, int]]:
    """A maze Tighe edited rather than redrew. The tracked document holds only his changes, so the
    original walls are drawn from the ROM, then his removals and additions applied. A full working
    document (one wall layer) is read as it is."""
    with zipfile.ZipFile(io.BytesIO(raw)) as package:
        names = {item.get("name") for item in ElementTree.fromstring(package.read("stack.xml")).iter("layer")}
    if ADDED not in names:
        return read_layers(raw, (wall_layer(raw, spec),))[0]
    added, removed = read_layers(raw, (ADDED, REMOVED))
    layers = export.BabyArt(rom, json.loads(export.SPEC.read_text()), maze_number, maze_number).layers()
    walls: dict[Point, tuple[int, int, int]] = {}
    for key in ("walls", "ghost-house", "escape-routes", "escape-doors"):
        walls.update(opaque(layers[key]))
    for point in removed:
        walls.pop(point, None)
    walls.update(added)
    return walls


def refuse(points, reason: str) -> None:
    if points:
        raise ArtworkError(f"{reason}: {sorted(points)[:12]}")


def outer_walls(walls: set[Point], doors: set[Point]) -> set[Point]:
    """Connected shapes that reach the left or right edge or hold a door."""
    left, outer = set(walls), set()
    while left:
        queue = [left.pop()]
        shape = set(queue)
        while queue:
            x, y = queue.pop()
            for point in ((x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                if point in left:
                    left.remove(point)
                    shape.add(point)
                    queue.append(point)
        if shape & doors or any(x in (0, WIDTH - 1) for x, _ in shape):
            outer |= shape
    return outer


def maze_data(rom: bytes, settings: dict[str, Any], maze_number: int, walls: dict[Point, tuple[int, int, int]],
              bars: set[Point]) -> dict[int, bytes]:
    """New bytes for one maze, by ROM address. Sizes never change."""
    spec = json.loads(export.SPEC.read_text())
    art = export.BabyArt(rom, spec, maze_number, maze_number)
    maze, palette = art.maze, {key: value[:3] for key, value in art.rgb.items() if key > 1}
    nearest = {rgb: min(palette, key=lambda key: sum((a - b) ** 2 for a, b in zip(palette[key], rgb)))
               for rgb in set(walls.values())}
    scheme = settings["mazes"][str(maze_number)].get("colors")
    if scheme:
        # Two art colors: one marks outer walls (slot 1), the other inner walls (original slot 2
        # or 3). The level table gets the scheme's colors; there are no painted doors.
        outer_art, inner_art = number(scheme["outer_art"]), number(scheme["inner_art"])
        refuse([p for p, rgb in walls.items() if nearest[rgb] not in (outer_art, inner_art)], "unexpected wall color")
        doors: set[Point] = set()
        marked_outer = {p for p, rgb in walls.items() if nearest[rgb] == outer_art}
        refuse([(x, y) for x, y in marked_outer if (WIDTH - 1 - x, y) not in marked_outer],
               "the left and right halves differ in wall color")
        keep_palette = bool(scheme.get("keep_original_level_colors"))
        if not keep_palette:
            door, outer_color, inner_color = (number(scheme[key]) for key in ("dots", "outer", "inner"))
    else:
        wall, painted, door = (number(settings[key]) for key in ("wall_color", "art_door_color", "door_color"))
        refuse([point for point, rgb in walls.items() if nearest[rgb] not in (wall, painted)], "unexpected wall color")
        doors = {point for point, rgb in walls.items() if nearest[rgb] == painted}
        marked_outer = None
        outer_color = inner_color = wall
        keep_palette = False
    refuse([p for p in walls if not (0 <= p[0] < WIDTH and 0 <= p[1] < HEIGHT)], "ink outside the canvas")
    refuse([(x, y) for x, y in walls if (WIDTH - 1 - x, y) not in walls
            or ((x, y) in doors) != ((WIDTH - 1 - x, y) in doors)], "the left and right halves differ")
    refuse(set(walls) & {export.portrait_point(*point) for point in art.corridor()}, "ink in a corridor center")
    refuse(set(walls) & LIVES, "ink under the lives icons")
    energizers = {export.portrait_point(x, y) for x in range(32, 256) for y in range(192)
                  if baby_maze.pattern_offset(x, y) in art.energizer_cells}
    refuse(set(walls) & energizers, "ink in an energizer cell")
    pellets = {((191 - y - dy) // 4, (x + dx - export.TOP) // 8) for x, y in maze.pellets for dx in (0, 1) for dy in (0, 1)}

    # Inner walls keep the original slot of their area, so later levels hide the same walls.
    outer = marked_outer if marked_outer is not None else outer_walls(set(walls), doors)
    original = {point: maze.codes[47 - point[0] // 4, point[1] // 8 + baby_maze.FIRST_COLUMN] for point in walls}
    refuse([p for p in walls if p not in outer and p not in doors and original[p] not in (2, 3)],
           "inner wall outside the original inner wall areas")
    blocks: dict[Point, set[int]] = {}
    for x, y in walls:
        slot = DOOR if (x, y) in doors else OUTER if (x, y) in outer else original[x, y]
        blocks.setdefault((x // 4, y // 8), set()).add(slot)
    refuse([(x * 4, y * 8) for (x, y), slots in blocks.items() if len(slots) > 1], "two wall colors in a 4x8 block")
    refuse([(x * 4, y * 8) for (x, y), slots in blocks.items() if (x, y) in pellets and slots != {DOOR}],
           "walls share a 4x8 block with a pellet")

    def ink(points, x: int, y: int) -> int:
        """One pattern byte at native cell x, scanline y."""
        return sum(0x80 >> bit for bit in range(8) if export.portrait_point(x + bit, y) in points)

    # Energizer shapes are stored inside the wall bitmap, so their bytes stay original.
    bitmap = bytearray()
    for row in range(baby_maze.HALF_ROWS):
        for column in range(baby_maze.FIRST_COLUMN, 32):
            for line in range(8):
                offset = baby_maze.pattern_offset(column * 8, row * 8 + line)
                bitmap.append(maze.patterns[offset] if offset in art.energizer_cells
                              else ink(walls, column * 8, row * 8 + line))
    codes = bytearray()
    for row in range(baby_maze.HALF_ROWS):
        for byte in range(baby_maze.COLOR_ROWS):
            value = 0
            for part in range(4):
                line, column = row * 2 + part % 2, baby_maze.FIRST_COLUMN + byte * 2 + part // 2
                slots = blocks.get((47 - line, column - baby_maze.FIRST_COLUMN))
                value |= (min(slots) if slots else maze.codes[line, column]) << 6 - 2 * part
            codes.append(value)
    result = {maze.addresses["patterns"]: bytes(bitmap), maze.addresses["colors"]: bytes(codes)}

    # The bar routine replaces whole bytes, so each byte also has to carry the wall it crosses.
    start = maze.addresses["tunnel_bars"]
    size = rom.index(0x0F, start + 2 - BASE) + BASE - start - 2
    covered, filled = set(), bytearray()
    for index in range(size):
        values = set()
        for offset in baby_maze.tunnel_bars(rom, maze):
            x, y = offset & 0xF8, (offset >> 8) * 8 + (offset & 7)
            first = baby_maze.word(rom, start) + index * 8 & 0xF8
            if x == first:
                values.add(ink(bars | set(walls), x, y))
                covered |= {export.portrait_point(x + bit, y) for bit in range(8)}
        if len(values) != 1 or 0x0F in values:
            raise ArtworkError("the side tunnel bars cannot be drawn by the original routine")
        filled += bytes(values)
    refuse(bars - covered, "side tunnel bar outside its original cells")
    result[start + 2] = bytes(filled)

    # Table order is slot 2, slot 3, slot 0, slot 1. A black inner slot stays black.
    # keep_original_level_colors leaves every level's table as the original has it.
    for level in ([] if keep_palette else range(maze_number, 17, 3)):
        _, _, two, three = baby_maze.palette(rom, level)
        inner = [0x11 if old == 0x11 else inner_color << 4 | 1 for old in (two, three)]
        result[baby_maze.PALETTES + (level - 1) * 4] = bytes((*inner, door << 4 | 1, outer_color << 4 | 1))
    return result


def base_changes(spec: dict[str, Any], original: bytes) -> list[dict[str, Any]]:
    """frightened-ghosts-build-02's changes, recomputed from tracked art and checked by hash."""
    import build_frightened_ghosts as frightened
    ghosts = frightened.load_spec()
    changes = frightened.rom_changes(ghosts, frightened.read_art(ROOT / ghosts["artwork_directory"], ghosts))
    if rom_remapper.sha256_bytes(artwork.declared_image(spec, original, changes)) != spec["base_output_sha256"]:
        raise ArtworkError("the recomputed base is not the recorded frightened-ghosts-build-02")
    return changes


def rom_changes(spec: dict[str, Any], original: bytes, data: dict[int, bytes]) -> list[dict[str, Any]]:
    """The base build's changes plus the maze data."""
    changes = base_changes(spec, original)
    for start, value in sorted(data.items()):
        old = original[start - BASE:start - BASE + len(value)]
        if old == value:
            continue
        place = {"cpu": "vidiot_mc6809", "address_space": "program",
                 "start": f"0x{start:04X}", "end_exclusive": f"0x{start + len(value):04X}"}
        changes.append({"id": f"maze_data_{start:04x}", "semantic_symbol": f"MAZE_DATA_{start:04X}",
                        "classification": "modified", "feature_id": spec["feature_id"],
                        "rationale": "Tighe's maze walls, in the original format and place.",
                        "original": place, "destination": place, "expected_hex": old.hex(),
                        "source": {"kind": "inline_hex", "hex": value.hex()}})
    return changes


def maze_inputs(spec: dict[str, Any], original: bytes, key: str, raw: bytes):
    """One maze's wall pixels (with art colors) and side tunnel bar pixels."""
    if spec["mazes"][key].get("bars") == "original":
        # Bars left as the original: read them from the ROM, so the document need not hold them.
        walls = edited_walls(raw, spec, original, int(key))
        layers = export.BabyArt(original, json.loads(export.SPEC.read_text()), int(key), int(key)).layers()
        bars = opaque(layers["side-tunnel-bars"])
    else:
        walls, bars = read_layers(raw, (wall_layer(raw, spec), bar_layer(raw, spec)))
    for x, y in spec["mazes"][key].get("approved_removals", []):
        walls.pop((x, y), None)  # single pixels Tighe approved removing; listed in the spec
    if spec["mazes"][key].get("mirror_right_half"):
        # The hardware stores the right half and mirrors it. Art whose halves differ (for example
        # diagonal hatching in one direction on both sides) is shown as the hardware will draw it.
        right = {(x, y): rgb for (x, y), rgb in walls.items() if x >= WIDTH // 2}
        walls = right | {(WIDTH - 1 - x, y): rgb for (x, y), rgb in right.items()}
    return walls, bars


def art_data(spec: dict[str, Any], original: bytes, artwork_files: dict[str, Path] | None = None):
    """Every maze's new ROM bytes, its wall pixels and its artwork file hash."""
    data, walls_by_maze, sources = {}, {}, {}
    for key, item in spec["mazes"].items():
        path = (artwork_files or {}).get(key) or ROOT / item["artwork"]
        raw = path.read_bytes()
        walls, bars = maze_inputs(spec, original, key, raw)
        data.update(maze_data(original, spec, int(key), walls, set(bars)))
        walls_by_maze[key] = walls
        sources[f"maze-{key}"] = graphics.sha256(raw)
    return data, walls_by_maze, sources


def build(spec: dict[str, Any], parent: Path, artwork_files: dict[str, Path] | None = None) -> dict[str, Any]:
    """artwork_files replaces a maze's tracked artwork, for example {"1": working .ora}."""
    semantic = rom_remapper.read_json(colors.SEMANTIC_SPEC)
    original, _, _ = rom_remapper.load_archive(semantic, colors.ARCHIVE)
    data, walls_by_maze, sources = art_data(spec, original, artwork_files)
    masks = {}
    for key, walls in walls_by_maze.items():
        mask = masks[f"maze-{key}_walls.png"] = Image.new("L", (WIDTH, HEIGHT))
        for point in walls:
            mask.putpixel(point, 1)
    changes = rom_changes(spec, original, data)
    identity = rom_remapper.sha256_bytes(artwork.declared_image(spec, original, changes))

    for _, path in artwork.numbered_builds(parent, spec["build_prefix"]):
        audit = path / "build_audit.json"
        if audit.exists() and json.loads(audit.read_text()).get("output_sha256") == identity:
            return {"output_directory": str(path), "status": "unchanged", **json.loads(audit.read_text())}
    now = datetime.now().astimezone()
    output = artwork.next_build(parent, spec["build_prefix"], now)
    extra = {"built_at": now.isoformat(timespec="seconds"), "base_build": spec["base_build"],
             "artwork_file_sha256": sources,
             "maze_data": {f"0x{start:04X}": len(value) for start, value in sorted(data.items())}}
    result = artwork.assemble({**spec, "spec_id": output.name}, changes, masks, extra, output, colors.ARCHIVE)
    artwork.record_history(result, extra["built_at"], spec.get("history_note", "Maze artwork: " + ", ".join(f"maze {key}" for key in spec["mazes"])))
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output-parent", type=Path, default=artwork.EXPERIMENTS)
    parser.add_argument("--spec", type=Path, default=SPEC, help="maze spec (default: maze-artwork builds 01 and 02)")
    parser.add_argument("--artwork", action="append", default=[], metavar="MAZE=FILE",
                        help="use this .ora for a maze instead of the tracked one, e.g. 1=working.ora")
    args = parser.parse_args()
    try:
        files = {key: Path(value).resolve() for key, value in (item.split("=", 1) for item in args.artwork)}
        result = build(json.loads(args.spec.read_text()), args.output_parent.resolve(), files)
    except (ArtworkError, colors.VariableRelocationError, artwork.shared.ExperimentError,
            rom_remapper.SemanticBuildError, OSError) as error:
        parser.exit(2, f"maze artwork error: {error}\n")
    print(json.dumps({key: value for key, value in result.items() if key not in ("members", "changed_bytes")}, indent=2))
    print(f'\nPlay:\ncd {ROOT} && mame babypac -rompath "{result["output_directory"]}/mame-roms" -window -skip_gameinfo')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
