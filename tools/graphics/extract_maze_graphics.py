#!/usr/bin/env python3
"""Export original maze graphics and prepare editable mazes (Prompt 0031).

Baby Pac-Man mazes are decoded from the verified ROM. Pac-Man and Ms. Pac-Man mazes use
their verified graphics ROMs with tile maps captured from the running games. Output is
local and ignored by Git. Files under working-artwork are created once and never changed.
"""

from __future__ import annotations

import argparse
import colorsys
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Any
import zipfile

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baby_maze  # noqa: E402
import extract_ghost_graphics as graphics  # noqa: E402
from extract_ghost_graphics import CLEAR, INK, ROOT, ExtractionError, Writer, number, sha256  # noqa: E402

SPEC = ROOT / "specs/graphics/0031_mazes.json"
OUTPUT = ROOT / "artifacts/graphics/0031-maze-artwork"
CAPTURES = ROOT / "artifacts/analysis/0031-maze-graphics/tile-maps"
WIDTH, HEIGHT, TOP = 192, 224, 32   # maze area; TOP is its first row on the 192x256 screen
BLACK = (0, 0, 0, 255)
DIRECTORIES = ("baby-pac-man/original-tiles", "baby-pac-man/monochrome-masks", "baby-pac-man/color-previews",
               "baby-pac-man/complete-mazes", "pac-man/reference-tiles", "pac-man/complete-maze",
               "ms-pac-man/reference-tiles", "ms-pac-man/complete-mazes", "tile-sheets", "working-artwork")


def load_rom(spec: dict[str, Any], archive: Path) -> bytes:
    with zipfile.ZipFile(archive) as package:
        data = b"".join(package.read(name) for name in spec["baby_pac_man"]["members"])
    if sha256(data) != spec["baby_pac_man"]["combined_sha256"]:
        raise ExtractionError("babypac.zip is not the verified set-1 image")
    return data


def portrait_point(x: int, y: int) -> tuple[int, int]:
    """Native TMS9928A pixel to the portrait maze image."""
    return 191 - y, x - TOP


class BabyArt:
    """One maze in one level's colors, split into aligned portrait layers."""

    def __init__(self, rom: bytes, spec: dict[str, Any], maze_number: int, level: int) -> None:
        self.rom, self.level = rom, level
        self.rgb = {number(key): (*value[1], 255) for key, value in spec["tms9928a_palette"].items()}
        self.maze = baby_maze.decode(rom, maze_number)
        self.slots = baby_maze.palette(rom, level)
        self.colors = baby_maze.color_table(self.maze, self.slots)
        self.energizer_cells = {address + offset for base in baby_maze.ENERGIZERS
                                for address in (base, base + 0xFC) for offset in range(4)}
        opened = bytearray(self.maze.patterns)
        self.doors = {side: baby_maze.open_escape(opened, self.maze, side == "right") for side in ("right", "left")}
        self.bars = baby_maze.tunnel_bars(rom, self.maze)
        self.regions = spec["baby_pac_man"]["regions"][str(maze_number)]

    def foreground(self, offset: int) -> tuple[int, ...]:
        return self.rgb[self.colors[offset] >> 4]

    def layer(self, native_pixels) -> Image.Image:
        image = Image.new("RGBA", (WIDTH, HEIGHT), CLEAR)
        for x, y, color in native_pixels:
            image.putpixel(portrait_point(x, y), color)
        return image

    def ink(self, patterns: bytes):
        for y in range(192):
            for x in range(TOP, 256):
                if baby_maze.pixel(patterns, x, y):
                    offset = baby_maze.pattern_offset(x, y)
                    yield x, y, offset, self.foreground(offset)

    def layers(self) -> dict[str, Image.Image]:
        parts: dict[str, list] = {name: [] for name in ("walls", "ghost-house", "escape-routes", "escape-doors")}
        doors = self.doors["right"] | self.doors["left"]
        for x, y, offset, color in self.ink(self.maze.patterns):
            if offset in self.energizer_cells:
                continue  # Energizer shapes are stored inverted inside these cells.
            px, py = portrait_point(x, y)
            name = "walls"
            for region, boxes in self.regions.items():
                if any(left <= px <= right and top <= py <= bottom for left, top, right, bottom in boxes):
                    name = region
            if offset in doors:
                name = "escape-doors"
            parts[name].append((x, y, color))
        bars = []
        for offset, value in self.bars.items():
            y, column = (offset >> 8) * 8 + (offset & 7), offset & 0xF8
            bars += [(column + bit, y, self.foreground(offset)) for bit in range(8) if value & 0x80 >> bit]
        pellets = [(x + dx, y + dy, self.foreground(baby_maze.pattern_offset(x + dx, y + dy)))
                   for x, y in self.maze.pellets for dx in (0, 1) for dy in (0, 1)]
        energizers = []
        for offset in self.energizer_cells:
            y, column = (offset >> 8) * 8 + (offset & 7), offset & 0xF8
            energizers += [(column + bit, y, self.rgb[self.colors[offset] & 15]) for bit in range(8)
                           if not self.maze.patterns[offset] & 0x80 >> bit]
        result = {name: self.layer(value) for name, value in parts.items()}
        result["side-tunnel-bars"] = self.layer(bars)
        result["pellets"] = self.layer(pellets)
        result["energizers"] = self.layer(energizers)
        return result

    def corridor(self) -> set[tuple[int, int]]:
        """Native pixels the player's pellet test ($A9C2-$AA41) can read along corridors."""
        points = set()
        for node, (fixed, low, high) in self.maze.nodes.items():
            for moving in range(low, high + 1):
                y, x = (fixed, moving) if node <= baby_maze.LAST_X_NODE else (moving, fixed)
                if x + 8 < 256 and y + 7 < 192:
                    points.add((x + 8, y + 7))
        return points


def stack(*images: Image.Image, background: tuple[int, ...] | None = None) -> Image.Image:
    result = Image.new("RGBA", images[0].size, background or CLEAR)
    for image in images:
        result.alpha_composite(image)
    return result


def describe(mask: Image.Image) -> str:
    """Name a portrait 8x8 tile by its shape and the sides its ink touches."""
    data = mask.tobytes()
    rows = [data[start:start + 8] for start in range(0, 64, 8)]
    if sum(data) in (0, 64):
        return "solid" if data[0] else "empty"
    if len(set(rows)) == 1:
        return "straight-vertical"
    if all(len(set(row)) == 1 for row in rows):
        return "straight-horizontal"
    sides = "".join(name for name, box in (("N", (0, 0, 8, 1)), ("E", (7, 0, 8, 8)), ("S", (0, 7, 8, 8)),
                                             ("W", (0, 0, 1, 8))) if mask.crop(box).getbbox())
    if len(sides) == 2 and sides not in ("NS", "EW"):
        return f"corner-{sides}"
    return f"shape-touching-{sides}" if sides else "island"


def tile_mask(data: bytes) -> Image.Image:
    native = Image.new("L", (8, 8))
    native.putdata([data[y] >> (7 - x) & 1 for y in range(8) for x in range(8)])
    return graphics.portrait(native)


def atlas_8x(image: Image.Image, title: str, marks=None, labels: bool = True) -> Image.Image:
    """An 8x picture with pixel grid and portrait cell coordinates."""
    scale, margin = 8, 40
    size = (image.width * scale, image.height * scale)
    sheet = Image.new("RGB", (size[0] + margin, size[1] + margin), (32, 32, 32))
    base = Image.new("RGBA", image.size, BLACK)
    base.alpha_composite(image)
    sheet.paste(base.convert("RGB").resize(size, Image.Resampling.NEAREST), (margin, margin))
    draw = ImageDraw.Draw(sheet)
    draw.text((margin, 4), title, fill=(255, 255, 255))
    for step in range(image.width + 1):
        draw.line((margin + step * scale, margin, margin + step * scale, margin + size[1]),
                  fill=(110, 110, 110) if step % 8 == 0 else (45, 45, 45))
    for step in range(image.height + 1):
        draw.line((margin, margin + step * scale, margin + size[0], margin + step * scale),
                  fill=(110, 110, 110) if step % 8 == 0 else (45, 45, 45))
    for column in range(image.width // 8):
        draw.text((margin + column * 64 + 24, 24), f"{column:02d}", fill=(255, 255, 0))
    for row in range(image.height // 8):
        draw.text((12, margin + row * 64 + 26), f"{row:02d}", fill=(255, 255, 0))
    if marks:
        marks(draw, margin, scale)
    return sheet


def open_raster(layers: list[tuple[str, Image.Image, bool]]) -> bytes:
    """A layered OpenRaster (.ora) file, listed bottom layer first."""
    def png(image: Image.Image) -> bytes:
        stream = io.BytesIO()
        image.save(stream, "PNG")
        return stream.getvalue()

    width, height = layers[0][1].size
    rows = "".join(
        f'<layer name="{name}" src="data/layer{index:02d}.png" x="0" y="0" opacity="1.0" '
        f'visibility="{"visible" if visible else "hidden"}"/>' for index, (name, _, visible) in reversed(list(enumerate(layers))))
    merged = stack(*[image for _, image, visible in layers if visible])
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as package:
        package.writestr("mimetype", "image/openraster", zipfile.ZIP_STORED)
        package.writestr("stack.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<image version="0.0.3" w="{width}" '
                                      f'h="{height}"><stack>{rows}</stack></image>\n')
        for index, (_, image, _) in enumerate(layers):
            package.writestr(f"data/layer{index:02d}.png", png(image))
        package.writestr("mergedimage.png", png(merged))
        package.writestr("Thumbnails/thumbnail.png", png(merged))
    return stream.getvalue()


def create_once(path: Path, data: bytes) -> bool:
    """Working artwork: create when absent, otherwise leave it alone."""
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return True


def png_bytes(image: Image.Image) -> bytes:
    stream = io.BytesIO()
    image.save(stream, "PNG")
    return stream.getvalue()


def navigation_overlay(art: BabyArt) -> Image.Image:
    """Corridor center lines, one color per record, with record ends in white."""
    image = Image.new("RGBA", (WIDTH, HEIGHT), CLEAR)
    for node, (fixed, low, high) in art.maze.nodes.items():
        red, green, blue = colorsys.hsv_to_rgb(node * 0.381966 % 1, 0.75, 1)
        color = (round(red * 255), round(green * 255), round(blue * 255), 255)
        for moving in range(low, high + 1):
            y, x = (fixed, moving) if node <= baby_maze.LAST_X_NODE else (moving, fixed)
            if x + 8 < 256 and y + 7 < 192:
                image.putpixel(portrait_point(x + 8, y + 7), INK if moving in (low, high) else color)
    return image


def extract_baby(writer: Writer, spec: dict[str, Any], rom: bytes) -> dict[str, Any]:
    prefix = "baby-pac-man"
    tiles: dict[bytes, str] = {b"\0" * 8: "T000"}
    order: list[tuple[str, bytes]] = []
    arts = [BabyArt(rom, spec, item, item) for item in (1, 2, 3)]

    def tile_id(data: bytes) -> str:
        if data not in tiles:
            tiles[data] = f"T{len(tiles):03d}"
            order.append((tiles[data], data))
        return tiles[data]

    mazes, created, colored = [], [], {}
    consumers: dict[str, list[str]] = {}
    for art in arts:
        maze, name = art.maze, f"maze-{art.maze.number}"
        folder = f"{prefix}/complete-mazes/{name}"
        layers = art.layers()
        path = art.corridor()
        keep_clear = art.layer([(x, y, (255, 0, 255, 255)) for x, y in path])
        walls = stack(*[layers[key] for key in ("walls", "ghost-house", "escape-routes", "escape-doors")])
        blocked = [point for point in path if walls.getpixel(portrait_point(*point))[3]]
        if blocked:
            raise ExtractionError(f"{name}: walls cover corridor centers")
        files = {}
        for index, key in enumerate(("walls", "ghost-house", "escape-routes", "escape-doors", "side-tunnel-bars",
                                     "pellets", "energizers"), 1):
            files[key] = writer.image(f"{folder}/{name}_layer-{index}_{key}.png", layers[key])
        files["house-and-escapes"] = writer.image(f"{folder}/{name}_ghost-house-and-escape-routes.png", stack(
            layers["ghost-house"], layers["escape-routes"], layers["escape-doors"], layers["side-tunnel-bars"]))
        files["pellets-and-energizers"] = writer.image(f"{folder}/{name}_pellets-and-energizers.png",
                                                       stack(layers["pellets"], layers["energizers"]))
        files["walls-complete"] = writer.image(f"{folder}/{name}_all-walls_transparent.png", walls)
        files["complete"] = writer.image(f"{folder}/{name}_complete.png", stack(
            walls, layers["pellets"], layers["energizers"], background=BLACK))
        opened = stack(*[layers[key] for key in ("walls", "ghost-house", "escape-routes", "pellets", "energizers")],
                       background=BLACK)
        files["complete-escapes-open"] = writer.image(f"{folder}/{name}_complete_escapes-open.png", opened)
        navigation = navigation_overlay(art)
        files["navigation"] = writer.image(f"{folder}/reference/{name}_navigation-overlay.png", navigation)
        files["keep-clear"] = writer.image(f"{folder}/reference/{name}_keep-clear-overlay.png", keep_clear)

        cells, labels = [], {}
        pellet_cells = {(x + dx >> 3, y + dy >> 3) for x, y in maze.pellets for dx in (0, 1) for dy in (0, 1)}
        doors = {offset & ~7: side for side, offsets in art.doors.items() for offset in offsets}
        bars = {offset & ~7 for offset in art.bars}
        with_pellets = bytearray(maze.patterns)
        baby_maze.add_pellets(with_pellets, maze)
        for row in range(HEIGHT // 8):
            for column in range(WIDTH // 8):
                cell_x, cell_y = row + TOP // 8, 23 - column
                offset = cell_y * 256 + cell_x * 8
                data = bytes(maze.patterns[offset:offset + 8])
                stored_row = min(cell_y, 23 - cell_y)
                dynamic = []
                if (cell_x, cell_y) in pellet_cells:
                    dynamic.append("pellet")
                if any(offset + line in art.energizer_cells for line in range(8)):
                    dynamic.append("energizer")
                if offset in doors:
                    dynamic.append(f"escape-door-{doors[offset]}")
                if offset in bars:
                    dynamic.append("side-tunnel-bar")
                if cell_x == 31 and 9 <= cell_y <= 14:
                    dynamic.append("lives-icons")
                identity = tile_id(data)
                labels[column, row] = identity
                consumers.setdefault(identity, []).append(f"{name}:{column},{row}")
                colors = bytes(art.colors[offset:offset + 8])
                base_colors = bytes(art.slots[maze.codes[cell_y * 2 + half, cell_x]] for half in (0, 1) for _ in range(4))
                if any(data):
                    colored.setdefault((identity, base_colors), data)
                cells.append({
                    "column": column, "row": row, "tile": identity, "pattern": data.hex(),
                    "pattern_vram": f"0x{0x2000 + offset:04X}", "color_vram": f"0x{offset:04X}",
                    "name_vram": f"0x{0x1800 + offset // 8:04X}",
                    "pattern_rom": f"0x{maze.addresses['patterns'] + stored_row * 224 + (cell_x - 4) * 8:04X}",
                    "mirrored_from_right_half": cell_y >= 12,
                    "color_rom": f"0x{maze.addresses['colors'] + stored_row * 14 + (cell_x - 4) // 2:04X}",
                    "color_slots": [maze.codes[cell_y * 2, cell_x], maze.codes[cell_y * 2 + 1, cell_x]],
                    "colors": colors.hex(), "dynamic": dynamic,
                    **({"pattern_with_pellets": bytes(with_pellets[offset:offset + 8]).hex()} if "pellet" in dynamic else {})})

        def marks(draw: ImageDraw.ImageDraw, margin: int, scale: int, values=labels) -> None:
            for (column, row), identity in values.items():
                if identity != "T000":
                    draw.text((margin + column * 64 + 3, margin + row * 64 + 2), identity, fill=(255, 255, 255))

        full = stack(walls, layers["pellets"], layers["energizers"])
        files["tile-positions"] = writer.image(f"{folder}/reference/{name}_tile-positions_8x.png", atlas_8x(
            full, f"Baby Pac-Man {name}: tile IDs, columns and rows (8x8 cells, portrait)", marks))

        def nodes(draw: ImageDraw.ImageDraw, margin: int, scale: int, current=maze) -> None:
            for node, (fixed, low, high) in current.nodes.items():
                middle = min((low + high) // 2, 247)
                y, x = (fixed, middle) if node <= baby_maze.LAST_X_NODE else (middle, fixed)
                px, py = portrait_point(min(x + 8, 255), min(y + 7, 191))
                draw.text((margin + px * scale - 8, margin + py * scale - 5), f"{node:02X}", fill=(255, 255, 255))

        dim = stack(walls)
        dim.putalpha(dim.getchannel("A").point(lambda value: value * 2 // 5))
        files["navigation-labeled"] = writer.image(f"{folder}/reference/{name}_navigation_8x.png", atlas_8x(
            stack(dim, navigation), f"Baby Pac-Man {name}: corridor records (hex) from ${maze.addresses['navigation']:04X}", nodes))
        writer.json(f"{prefix}/complete-mazes/{name}/{name}_manifest.json", {
            "maze": maze.number, "levels": [level for level in range(1, 17) if (level - 1) % 3 + 1 == maze.number],
            "image_size": [WIDTH, HEIGHT], "screen_offset_in_portrait": [0, TOP],
            "to_native": "native x = image y + 32, native y = 191 - image x",
            "rom": {key: f"0x{value:04X}" for key, value in maze.addresses.items()},
            "colors_shown": {"level": art.level, "slots_0_to_3": [f"0x{value:02X}" for value in art.slots],
                             "slot_0": "pellets", "all_levels": {str(level): [f"0x{v:02X}" for v in baby_maze.palette(rom, level)]
                                                                  for level in range(1, 17) if (level - 1) % 3 + 1 == maze.number}},
            "pellets_native_xy": maze.pellets, "pellet_count": maze.pellet_count,
            "energizer_color_addresses": [f"0x{value:04X}" for value in baby_maze.ENERGIZERS],
            "escape_door_vram": {side: sorted(f"0x{0x2000 + value:04X}" for value in offsets) for side, offsets in art.doors.items()},
            "side_tunnel_bar_vram": {f"0x{0x2000 + key:04X}": f"0x{value:02X}" for key, value in sorted(art.bars.items())},
            "navigation_nodes": {f"0x{node:02X}": {"axis": "native x" if node <= baby_maze.LAST_X_NODE else "native y",
                                                    "fixed": fixed, "low": low, "high": high}
                                 for node, (fixed, low, high) in sorted(maze.nodes.items())},
            "rendering_routines": spec["baby_pac_man"]["routines"], "files": files, "cells": cells})
        mazes.append({"maze": name, "cells": len(cells), "used_tiles": len({cell["tile"] for cell in cells} - {"T000"}),
                      "used_tiles_in_stored_half": len({cell["tile"] for cell in cells if not cell["mirrored_from_right_half"]} - {"T000"})})

        edit = stack(walls, background=BLACK)
        guides = [("black background", Image.new("RGBA", (WIDTH, HEIGHT), BLACK), True),
                  ("EDIT walls", walls, True), ("guide pellets", layers["pellets"], True),
                  ("guide energizers", layers["energizers"], True),
                  ("guide side-tunnel bars", layers["side-tunnel-bars"], False),
                  ("guide KEEP CLEAR (hide before export)", keep_clear, False),
                  ("guide navigation", navigation, False)]
        work = writer.root / "working-artwork"
        for target, data in ((f"{name}_EDIT.png", png_bytes(edit)), (f"{name}_EDIT_layers.ora", open_raster(guides)),
                             (f"guides/{name}_pellets-and-energizers.png", png_bytes(stack(layers["pellets"], layers["energizers"]))),
                             (f"guides/{name}_side-tunnel-bars.png", png_bytes(layers["side-tunnel-bars"])),
                             (f"guides/{name}_keep-clear.png", png_bytes(keep_clear)),
                             (f"guides/{name}_navigation.png", png_bytes(navigation))):
            if create_once(work / target, data):
                created.append(target)

    for level in range(1, 17):
        art = BabyArt(rom, spec, (level - 1) % 3 + 1, level)
        layers = art.layers()
        writer.image(f"{prefix}/color-previews/levels/level-{level:02d}_maze-{art.maze.number}.png", stack(
            *[layers[key] for key in ("walls", "ghost-house", "escape-routes", "escape-doors", "pellets", "energizers")],
            background=BLACK))

    # Pellets and energizers have their own identities: they are drawn over the wall tiles.
    pellet_forms: dict[bytes, str] = {}
    for art in arts:
        only = bytearray(0x1800)
        baby_maze.add_pellets(only, art.maze)
        for offset in range(0, 0x1800, 8):
            data = bytes(only[offset:offset + 8])
            if not any(data):
                continue
            identity = pellet_forms.setdefault(data, f"P{len(pellet_forms) + 1:03d}")
            consumers.setdefault(identity, []).append(
                f"maze-{art.maze.number}:{23 - (offset >> 8)},{(offset & 0xFF) // 8 - TOP // 8}")
    sheet, tile_list = [], []
    for identity, data in order + [(value, key) for key, value in pellet_forms.items()]:
        mask = tile_mask(data)
        kind = "pellet" if identity[0] == "P" else describe(mask)
        original = graphics.paint(mask, [CLEAR, INK])
        stem = f"{identity}_{kind}"
        tile_list.append({"id": identity, "kind": kind, "native_bytes": data.hex(),
                          "original": writer.image(f"{prefix}/original-tiles/{stem}.png", original)["file"],
                          "mask": writer.image(f"{prefix}/monochrome-masks/{stem}_mask.png",
                                               mask.point(lambda value: 255 * value).convert("1", dither=Image.Dither.NONE))["file"],
                          "consumers_maze_column_row": consumers[identity]})
        sheet.append((f"{identity}\n{kind}", original))
    energizer = arts[0].layers()["energizers"]
    left, top, _, _ = energizer.getbbox()
    single = energizer.crop((left, top, left + 8, top + 8))
    writer.image(f"{prefix}/original-tiles/E01_energizer.png", single)
    writer.image(f"{prefix}/monochrome-masks/E01_energizer_mask.png",
                 single.getchannel("A").convert("1", dither=Image.Dither.NONE))
    sheet.append(("E01\nenergizer", single))
    tile_list.append({"id": "E01", "kind": "energizer", "stored_as": "inverted pixels across two native cells; "
                      "shown with color byte 0x1F and hidden with 0x11",
                      "consumers_color_vram": [f"0x{value:04X}" for value in baby_maze.ENERGIZERS]})
    sheets(writer, "baby-pac-man_tiles", sheet, 12)
    palette = {number(key): (*value[1], 255) for key, value in spec["tms9928a_palette"].items()}
    colored_sheet = []
    for (identity, colors), data in sorted(colored.items()):
        native = Image.new("RGBA", (8, 8), CLEAR)
        for y in range(8):
            for x in range(8):
                if data[y] >> (7 - x) & 1:
                    native.putpixel((x, y), palette[colors[y] >> 4])
        image = graphics.portrait(native)
        label = "-".join(f"{value:02X}" for value in dict.fromkeys((colors[7], colors[0])))
        writer.image(f"{prefix}/color-previews/tiles/{identity}_colors-{label}.png", image)
        colored_sheet.append((f"{identity}\n${label}", image))
    sheets(writer, "baby-pac-man_tiles-in-color", colored_sheet, 16)
    writer.json(f"{prefix}/tiles_manifest.json", {
        "note": "IDs are offline identities. The original game has no shared tiles: every screen cell owns its pattern.",
        "byte_order": "native_bytes are TMS9928A rows; the PNG is rotated 90 degrees clockwise", "tiles": tile_list})
    return {"mazes": mazes, "unique_wall_tiles": len(order), "pellet_forms": len(pellet_forms),
            "unique_tile_and_color_pairs": len(colored), "working_files_created": created}


def sheets(writer: Writer, name: str, frames: list[tuple[str, Image.Image]], columns: int) -> None:
    graphics.sheets(writer, name, frames, columns, "tile-sheets")


# --- Pac-Man and Ms. Pac-Man ------------------------------------------------------

def capture(game: str, level: int, roms: Path) -> bytes:
    """Return the game's tile codes and colors ($4000-$47FF), from cache or MAME."""
    target = CAPTURES / f"{game}-level-{level + 1:02d}"
    if not target.with_suffix(".tiles").exists():
        CAPTURES.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="bpdx0031-") as directory:
            environment = {key: value for key, value in os.environ.items() if key not in {"DISPLAY", "WAYLAND_DISPLAY"}}
            environment.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", BPDX_OUT=str(target), BPDX_LEVEL=str(level))
            subprocess.run([os.environ.get("MAME_BIN", "mame"), game, "-rompath", str(roms), "-homepath", directory,
                            "-cfg_directory", directory, "-nvram_directory", directory, "-video", "none", "-sound", "none",
                            "-nothrottle", "-skip_gameinfo", "-seconds_to_run", "120", "-autoboot_script",
                            str(ROOT / "tools/mame/bpdx0031_pac_maze.lua")], cwd=directory, env=environment,
                           check=True, capture_output=True, timeout=300)
    return target.with_suffix(".tiles").read_bytes()


def extract_pac(writer: Writer, spec: dict[str, Any], key: str, roms: Path) -> dict[str, Any]:
    section = spec[key]
    found, missing = graphics.find_components(section["components"], sorted(roms.glob("*.zip")))
    if missing:
        raise ExtractionError(f"{section['game']}: missing {missing}")
    tiles, lookup, colors = (found[name]["data"] for name in ("tiles", "lookup", "colors"))
    prefix, used, records = section["directory"], {}, []

    def draw(code: int, color: int) -> Image.Image:
        raw = tiles[code * 16:code * 16 + 16]
        return graphics.paint(graphics.portrait(graphics.pac_pixels(raw, False)), graphics.pac_palette(lookup, colors, color))

    for item in section["mazes"]:
        memory = capture(section["mame_set"], item["level"] - 1, roms)
        layers = {name: Image.new("RGBA", (224, 248), CLEAR) for name in ("walls", "pellets", "energizers")}
        cells = []
        for address in range(0x40, 0x3C0):
            row = (address & 31) - 1
            if row < 0:
                continue
            column, code, color = 27 - (address - 0x40 >> 5), memory[address], memory[address + 0x400] & 0x1F
            image = used.setdefault((code, color), draw(code, color))
            layer = {0x10: "pellets", 0x14: "energizers"}.get(code, "walls")
            layers[layer].paste(image, (column * 8, row * 8))
            if image.getbbox():
                cells.append({"column": column, "row": row, "tile": f"0x{code:02X}", "color": f"0x{color:02X}",
                              "tile_ram": f"0x{0x4000 + address:04X}", "layer": layer})
        counts = {name: sum(cell["layer"] == name for cell in cells) for name in layers}
        if [counts["pellets"], counts["energizers"]] != [item["pellets"], 4]:
            raise ExtractionError(f"{section['game']} {item['name']}: unexpected pellets {counts}")
        stem = f"{prefix}/{section['maze_directory']}/{item['name']}"
        files = {name: writer.image(f"{stem}_{name}.png", image)["file"] for name, image in layers.items()}
        files["complete"] = writer.image(f"{stem}_complete.png", stack(*layers.values(), background=BLACK))["file"]
        labels = {(cell["column"], cell["row"]): cell["tile"][2:] for cell in cells if cell["layer"] != "pellets"}

        def marks(draw_: ImageDraw.ImageDraw, margin: int, scale: int, values=labels) -> None:
            for (column, row), text in values.items():
                draw_.text((margin + column * 64 + 3, margin + row * 64 + 2), text, fill=(255, 255, 255))

        files["tile-positions"] = writer.image(f"{stem}_tile-positions_8x.png", atlas_8x(
            stack(*layers.values()), f"{section['game']} {item['name']}: tile codes (hex), columns and rows", marks))["file"]
        records.append({**item, "size": [224, 248], "files": files, "cells": cells})
    frames = []
    for (code, color), image in sorted(used.items()):
        if image.getbbox():
            writer.image(f"{prefix}/reference-tiles/tile-{code:02X}_color-{color:02X}.png", image)
            frames.append((f"{code:02X}\ncolor {color:02X}", image))
    sheets(writer, f"{prefix}_maze-tiles", frames, 16)
    writer.json(f"{prefix}/maze_manifest.json", {
        "game": section["game"], "sources": {name: value["files"] for name, value in found.items()},
        "tile_maps": "captured from the running verified game; pixels decoded from the graphics ROM", "mazes": records})
    return {"mazes": len(records), "tile_and_color_pairs": len(frames)}


def palette_files(writer: Writer, spec: dict[str, Any], art: BabyArt) -> None:
    """GIMP palette, swatches and a labelled picture of the color rule."""
    entries = [(number(key), *value) for key, value in spec["tms9928a_palette"].items()]
    lines = ["GIMP Palette", "Name: TMS9928A (Baby Pac-Man)", "Columns: 5", "#"]
    lines += [f"{rgb[0]:3d} {rgb[1]:3d} {rgb[2]:3d}\t${index:X} {name}" for index, name, rgb in entries]
    writer.data("tile-sheets/tms9928a_palette.gpl", ("\n".join(lines) + "\n").encode())
    swatch = Image.new("RGB", (5 * 110, 3 * 64), (32, 32, 32))
    draw = ImageDraw.Draw(swatch)
    for position, (index, name, rgb) in enumerate(entries):
        x, y = position % 5 * 110, position // 5 * 64
        draw.rectangle((x + 4, y + 4, x + 104, y + 42), fill=tuple(rgb), outline=(128, 128, 128))
        draw.text((x + 6, y + 46), f"${index:X} {name}", fill=(255, 255, 255))
    writer.image("tile-sheets/tms9928a_palette_swatches.png", swatch)

    layers = art.layers()
    examples = []
    for title, layer, box in spec["baby_pac_man"]["color_examples"]:
        image = stack(*[layers[name] for name in layer], background=BLACK).crop(tuple(box))
        examples.append((title, image))
    sheet = Image.new("RGB", (len(examples) * 340 + 10, 370), (32, 32, 32))
    draw = ImageDraw.Draw(sheet)
    for position, (title, image) in enumerate(examples):
        x, y, scale = position * 340 + 10, 50, 20
        draw.multiline_text((x, 6), title, fill=(255, 255, 255))
        sheet.paste(image.convert("RGB").resize((image.width * scale, image.height * scale), Image.Resampling.NEAREST), (x, y))
        for column in range(image.width):
            for group in range(image.height // 8):
                top = y + group * 8 * scale
                draw.rectangle((x + column * scale, top, x + (column + 1) * scale - 1, top + 8 * scale - 1), outline=(255, 255, 0))
    writer.image("tile-sheets/color-rule_examples.png", sheet)


README = """Original maze graphics (Prompt 0031). Local use only: never commit these files.

EDIT THESE, in working-artwork/:
  maze-1_EDIT.png          levels 1, 4, 7, 10, 13, 16
  maze-2_EDIT.png          levels 2, 5, 8, 11, 14
  maze-3_EDIT.png          levels 3, 6, 9, 12, 15
  maze-N_EDIT_layers.ora   the same maze with pellet and corridor guide layers
  guides/                  the guides as separate transparent PNGs

The extraction tool creates working-artwork files once and never changes them again.

Rules: keep 192x224 pixels. Use only the 15 colors in tile-sheets/tms9928a_palette.gpl.
Within each 1-wide by 8-tall strip (rows 0-7, 8-15, ...) use at most two colors.
Keep corridors black where the keep-clear guide is magenta.

Everything else is reference and can be regenerated with: make maze-graphics-0031
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--roms", type=Path, default=ROOT / "roms")
    args = parser.parse_args()
    writer = Writer(args.output.resolve())
    try:
        spec = json.loads(SPEC.read_text())
        for name in DIRECTORIES:
            (writer.root / name).mkdir(parents=True, exist_ok=True)
        rom = load_rom(spec, args.roms / "babypac.zip")
        writer.data("README.txt", README.encode())
        result = {"baby_pac_man": extract_baby(writer, spec, rom)}
        palette_files(writer, spec, BabyArt(rom, spec, 1, 1))
        for key in ("pac_man", "ms_pac_man"):
            result[key] = extract_pac(writer, spec, key, args.roms.resolve())
    except (ExtractionError, OSError, KeyError, zipfile.BadZipFile, subprocess.SubprocessError) as error:
        print(f"0031 extraction error: {error}", file=sys.stderr)
        return 2
    result.update(files_written=writer.written, files_unchanged=writer.unchanged)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
