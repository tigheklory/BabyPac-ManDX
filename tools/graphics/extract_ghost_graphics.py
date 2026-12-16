#!/usr/bin/env python3
"""Export the original ghost graphics for editing (Prompt 0028).

Pixels come only from ROM members whose hashes match the specifications. Output
goes to ignored artifacts. The working-artwork directory is created once and is
never written again. A file that already exists with different contents is an error.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
from typing import Any
import zipfile

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
BABY_SPEC = ROOT / "specs/graphics/0028_baby_pac_man_ghosts.json"
PAC_SPEC = ROOT / "specs/graphics/0028_pac_man_ghosts.json"
OUTPUT = ROOT / "artifacts/graphics/0028-ghost-artwork"
DIRECTORIES = ("baby-pac-man/original-frames", "baby-pac-man/monochrome-masks",
               "baby-pac-man/color-previews", "pac-man/original-frames",
               "pac-man/color-previews", "sprite-sheets", "working-artwork")
SCALE = 8
CLEAR = (0, 0, 0, 0)
INK = (255, 255, 255, 255)


class ExtractionError(RuntimeError):
    """A source or output check failed."""


def number(value: str) -> int:
    return int(value, 0)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# --- Decoders -------------------------------------------------------------------

def tms_sprite(pattern: bytes) -> Image.Image:
    """Decode one 16x16 TMS9928A pattern to a native-orientation mask (0/1)."""
    if len(pattern) != 32:
        raise ExtractionError("a 16x16 TMS9928A pattern is 32 bytes")
    image = Image.new("L", (16, 16))
    for y in range(16):
        row = pattern[y] << 8 | pattern[y + 16]
        for x in range(16):
            image.putpixel((x, y), row >> (15 - x) & 1)
    return image


def tms_bytes(mask: Image.Image) -> bytes:
    """Inverse of tms_sprite, used to prove that no pixel was lost."""
    rows = [sum(mask.getpixel((x, y)) << (15 - x) for x in range(16)) for y in range(16)]
    return bytes(row >> 8 for row in rows) + bytes(row & 0xFF for row in rows)


def portrait(image: Image.Image) -> Image.Image:
    """Native monitor orientation to the installed portrait orientation."""
    return image.transpose(Image.Transpose.ROTATE_270)  # PIL counts counter-clockwise


def landscape(image: Image.Image) -> Image.Image:
    return image.transpose(Image.Transpose.ROTATE_90)


def pac_pixels(data: bytes, sprite: bool) -> Image.Image:
    """Decode a Pac-Man 8x8 tile (16 bytes) or 16x16 sprite (64 bytes), native."""
    size = 16 if sprite else 8
    strips = (8, 16, 24, 0) if sprite else (8, 0)
    image = Image.new("L", (size, size))
    for y in range(size):
        for x in range(size):
            byte = data[strips[x // 4] + (y if y < 8 else y + 24)]
            bit = 7 - x % 4
            image.putpixel((x, y), (byte >> bit & 1) << 1 | byte >> (bit - 4) & 1)
    return image


def pac_palette(lookup: bytes, colors: bytes, code: int) -> list[tuple[int, int, int, int]]:
    """Four RGBA entries. Lookup value 0 is transparent on the sprite hardware.

    Levels follow the board's 1000/470/220 and 470/220 ohm resistor networks.
    """
    entries = []
    for pixel in range(4):
        index = lookup[code * 4 + pixel] & 0x0F
        raw = colors[index]
        levels = [sum(weight for bit, weight in group if raw >> bit & 1) for group in (
            ((0, 0x21), (1, 0x47), (2, 0x97)), ((3, 0x21), (4, 0x47), (5, 0x97)),
            ((6, 0x51), (7, 0xAE)))]
        entries.append(CLEAR if index == 0 else (*levels, 255))
    return entries


def paint(indices: Image.Image, colors: list[tuple[int, ...]]) -> Image.Image:
    image = Image.new("RGBA", indices.size, CLEAR)
    image.putdata([colors[value] for value in indices.tobytes()])
    return image


# --- Output ---------------------------------------------------------------------

class Writer:
    """Writes PNG and JSON files without ever replacing different contents."""

    def __init__(self, root: Path) -> None:
        self.root, self.written, self.unchanged = root, 0, 0

    def data(self, name: str, data: bytes) -> str:
        path = self.root / name
        if name.startswith("working-artwork"):
            raise ExtractionError("working-artwork belongs to Tighe")
        if path.exists():
            if path.read_bytes() != data:
                raise ExtractionError(f"refusing to replace differing file: {path}")
            self.unchanged += 1
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            self.written += 1
        return sha256(data)

    def image(self, name: str, image: Image.Image) -> dict[str, Any]:
        path = self.root / name
        if path.exists():  # Compare pixels: PNG bytes can vary with the Pillow version.
            with Image.open(path) as current:
                if current.mode != image.mode or current.size != image.size \
                        or current.tobytes() != image.tobytes():
                    raise ExtractionError(f"refusing to replace differing file: {path}")
            self.unchanged += 1
        else:
            stream = io.BytesIO()
            image.save(stream, "PNG")
            self.data(name, stream.getvalue())
        return {"file": name, "size": list(image.size), "pixel_sha256": sha256(image.tobytes())}

    def json(self, name: str, value: Any) -> None:
        self.data(name, (json.dumps(value, indent=2) + "\n").encode())


def sheets(writer: Writer, name: str, frames: list[tuple[str, Image.Image]], columns: int,
           folder: str = "sprite-sheets") -> list[str]:
    """One unlabelled native sheet and one labelled 8x sheet with a pixel grid."""
    width = max(image.width for _, image in frames)
    height = max(image.height for _, image in frames)
    rows = (len(frames) + columns - 1) // columns
    native = Image.new("RGBA", (width * columns, height * rows), CLEAR)
    cell = (width * SCALE + 24, height * SCALE + 52)
    large = Image.new("RGB", (cell[0] * columns, cell[1] * rows), (32, 32, 32))
    draw = ImageDraw.Draw(large)
    for index, (label, image) in enumerate(frames):
        column, row = index % columns, index // columns
        native.paste(image, (column * width, row * height))
        x, y = column * cell[0] + 12, row * cell[1] + 40
        for line, text in enumerate(label.split("\n")):
            draw.text((x, y - 36 + 11 * line), text, fill=(255, 255, 255))
        box = (image.width * SCALE, image.height * SCALE)
        scaled = image.resize(box, Image.Resampling.NEAREST)
        large.paste(Image.new("RGB", box, (0, 0, 0)), (x, y))
        large.paste(scaled, (x, y), scaled)
        for step in range(image.width + 1):
            shade = (130, 130, 130) if step % 8 == 0 else (70, 70, 70)
            draw.line((x + step * SCALE, y, x + step * SCALE, y + box[1]), fill=shade)
        for step in range(image.height + 1):
            shade = (130, 130, 130) if step % 8 == 0 else (70, 70, 70)
            draw.line((x, y + step * SCALE, x + box[0], y + step * SCALE), fill=shade)
    paths = [f"{folder}/{name}_native.png", f"{folder}/{name}_8x-labeled.png"]
    writer.image(paths[0], native)
    writer.image(paths[1], large)
    return paths


# --- Baby Pac-Man ---------------------------------------------------------------

def extract_baby(writer: Writer, archive: Path) -> dict[str, Any]:
    spec = json.loads(BABY_SPEC.read_text())
    source = spec["source"]
    with zipfile.ZipFile(archive) as package:
        member = package.read(source["member"])
    if sha256(member) != source["member_sha256"]:
        raise ExtractionError(f"{source['member']} is not the verified set-1 ROM")
    start = number(source["table_cpu_start"]) - number(source["member_cpu_base"])
    table = member[start:start + source["table_bytes"]]
    frames, masks, sheet = [], {}, []
    for pattern in spec["patterns"]:
        index = number(pattern["index"])
        raw = table[index * 8:index * 8 + 32]
        native = tms_sprite(raw)
        mask = portrait(native)
        if tms_bytes(landscape(mask)) != raw:
            raise ExtractionError("pattern did not survive a round trip")
        masks[pattern["index"]] = mask
        name = f"{pattern['name']}_pattern-{index:02X}.png"
        original = paint(mask, [CLEAR, INK])
        sheet.append((f"{pattern['name']}\npattern ${index:02X}", original))
        bits = mask.point(lambda value: 255 * value).convert("1", dither=Image.Dither.NONE)
        address = number(source["table_cpu_start"]) + index * 8
        frames.append({
            "id": f"baby-{index:02X}", "name": pattern["name"], "role": pattern["role"],
            "stored_as": "one ROM pattern", "direction": "none: the ROM has no directional ghost patterns",
            "rom": {"member": source["member"], "cpu_address": f"0x{address:04X}",
                    "member_offset": f"0x{address - number(source['member_cpu_base']):04X}",
                    "bytes": 32, "sha256": sha256(raw)},
            "sat_pattern_index": pattern["index"],
            "vram_address": f"0x{number(source['vram_start']) + index * 8:04X}",
            "size": [16, 16], "set_pixels": sum(mask.tobytes()),
            **{key: pattern[key] for key in ("consumers", "animation", "producer", "shown", "eyes", "feet")
               if key in pattern},
            "original": writer.image(f"baby-pac-man/original-frames/{name}", original),
            "mask": writer.image(f"baby-pac-man/monochrome-masks/{name.replace('.png', '_mask.png')}", bits),
            "previews": []})
    all_sheets = sheets(writer, "baby-pac-man_original-patterns", sheet, 7)
    colors = spec["palette"]["colors"]
    for set_name, assignments in spec["palette_sets"].items():
        sheet = []
        for item in assignments:
            for frame in frames:
                if frame["role"] not in item["roles"]:
                    continue
                label, rgb = colors[item["color"]]
                image = paint(masks[frame["sat_pattern_index"]], [CLEAR, (*rgb, 255)])
                name = (f"baby-pac-man/color-previews/{set_name}/{item['ghost']}_{item['state']}_"
                        f"{frame['name']}_color-{number(item['color']):02X}-{label}.png")
                frame["previews"].append({
                    "palette_set": set_name, "ghost": item["ghost"], "sat_entry": item["sat_entry"],
                    "state": item["state"], "when": item["when"], "tms9928a_color": item["color"],
                    "rgb": rgb, **writer.image(name, image)})
                sheet.append((f"{item['ghost']}\n{item['state']}\n{frame['name']} ${number(item['color']):02X}", image))
        all_sheets += sheets(writer, f"baby-pac-man_colors-{set_name}", sheet, 6)
    manifest = {"prompt": "0028", "source": source, "display": spec["display"],
                "palette_note": spec["palette"]["comment"],
                "distinctions": {
                    "stored": "seven ROM patterns, each listed once",
                    "runtime_composed": "none: ghosts are single uncomposed sprites and the ROM table reaches VRAM unchanged",
                    "palette_only": "every entry under previews; no separate pixel data exists for ghost colors, frightened or flashing"},
                "frames": frames, "sheets": all_sheets}
    writer.json("baby-pac-man/manifest.json", manifest)
    return {"status": "complete", "patterns": len(frames),
            "previews": sum(len(frame["previews"]) for frame in frames)}


# --- Pac-Man --------------------------------------------------------------------

def find_components(components: dict[str, Any], archives: list[Path]) -> tuple[dict, list[str]]:
    """Locate each needed ROM by SHA-1 in the given ZIP files."""
    available = {}
    for archive in archives:
        with zipfile.ZipFile(archive) as package:
            for member in package.infolist():
                if member.file_size <= 4096:
                    data = package.read(member)
                    available.setdefault(hashlib.sha1(data).hexdigest(), (archive.name, member.filename, data))
    found, missing = {}, []
    for name, component in components.items():
        for option in component["alternatives"]:
            if all(digest in available for _, digest in option):
                parts = [available[digest] for _, digest in option]
                data = b"".join(part[2] for part in parts)
                if len(data) != component["size"]:
                    raise ExtractionError(f"unexpected size for {name}")
                found[name] = {"data": data, "files": [
                    {"archive": part[0], "member": part[1], "sha1": digest}
                    for part, (_, digest) in zip(parts, option)]}
                break
        else:
            missing.append(" or ".join(
                " + ".join(f"{file} (SHA-1 {digest})" for file, digest in option)
                for option in component["alternatives"]))
    return found, missing


def pac_frame(frame: dict[str, Any], tiles: bytes, sprites: bytes) -> tuple[Image.Image, bytes]:
    """Return the portrait pixel-value image and its raw ROM bytes."""
    codes = [number(code) for code in frame["codes"]]
    if frame["kind"] == "sprite":
        raw = sprites[codes[0] * 64:codes[0] * 64 + 64]
        return portrait(pac_pixels(raw, True)), raw
    columns = frame["columns"]
    image = Image.new("L", (columns * 8, len(codes) // columns * 8))
    raw = b""
    for index, code in enumerate(codes):
        data = tiles[code * 16:code * 16 + 16]
        image.paste(portrait(pac_pixels(data, False)), (index % columns * 8, index // columns * 8))
        raw += data
    return image, raw


def extract_pac(writer: Writer, archives: list[Path]) -> dict[str, Any]:
    spec = json.loads(PAC_SPEC.read_text())
    found, missing = find_components(spec["source"]["components"], archives)
    status = writer.root / "pac-man/MISSING_ROMS.txt"
    if missing:
        status.write_text(
            "The Pac-Man ghost frames are not extracted yet.\n\n"
            "These original graphics ROMs were not found in any ZIP in the project's roms directory:\n"
            + "".join(f"  - {item}\n" for item in missing)
            + "\nAdd them to a ZIP there, then run: make ghost-graphics-0028\n")
        return {"status": "missing ROMs", "missing": missing,
                "found": [file for item in found.values() for file in item["files"]]}
    status.unlink(missing_ok=True)
    tiles, sprites = found["tiles"]["data"], found["sprites"]["data"]
    lookup, colors = found["lookup"]["data"], found["colors"]["data"]
    frames, originals, previews = [], [], []
    for frame in spec["frames"]:
        indices, raw = pac_frame(frame, tiles, sprites)
        code = "-".join(f"{number(item):02X}" for item in frame["codes"])
        variants = [(item, frame["state"]) for item in frame["palettes"]]
        if "eyes_palette" in frame:
            variants.append((frame["eyes_palette"], "returning eyes"))
        short = frame["name"].replace("intermission-", "int").replace("_frame-", " ").replace("_stage-", " ")
        region = "sprites" if frame["kind"] == "sprite" else "tiles"
        unit = 64 if frame["kind"] == "sprite" else 16
        entry = {"id": f"pac-{frame['kind']}-{code}", "name": frame["name"], "state": frame["state"],
                 "direction": frame["direction"], "animation_frame": frame["frame"],
                 "stored_as": "one sprite" if frame["kind"] == "sprite" else "separate 8x8 tiles composed at runtime",
                 "graphics_index": frame["codes"], "rom_region": region,
                 "rom_offsets": [f"0x{number(item) * unit:04X}" for item in frame["codes"]],
                 "rom_sha256": sha256(raw), "size": list(indices.size), "previews": []}
        for position, (palette, state) in enumerate(variants):
            image = paint(indices, pac_palette(lookup, colors, number(palette)))
            label = spec["palette_names"][palette]
            stem = f"{frame['name']}_{region[:-1]}-{code}"
            if position == 0:
                entry["original"] = {"palette": palette, **writer.image(
                    f"pac-man/original-frames/{stem}.png", image)}
                originals.append((f"{short}\n${code}", image))
            entry["previews"].append({"palette": palette, "palette_name": label, "state": state,
                **writer.image(f"pac-man/color-previews/{label}_{stem}.png", image)})
            previews.append((f"{label}\n{short}\n${code}", image))
        frames.append(entry)
    all_sheets = sheets(writer, "pac-man_original-frames", originals, 8)
    all_sheets += sheets(writer, "pac-man_color-previews", previews, 10)
    writer.json("pac-man/manifest.json", {
        "prompt": "0028", "source": {**{key: spec["source"][key] for key in ("game", "maker", "year", "revision")},
                                     "files": {name: item["files"] for name, item in found.items()}},
        "display": {"rotation": "native image rotated 90 degrees clockwise"},
        "distinctions": {
            "stored": "each frames entry; the body patterns contain the eyes as separate pixel values",
            "runtime_composed": "entries whose stored_as is separate 8x8 tiles",
            "palette_only": "previews; returning eyes are the body patterns with palette 0x19, which hides the body"},
        "frames": frames, "sheets": all_sheets})
    return {"status": "complete", "patterns": len(frames), "previews": len(previews)}


README = """Original ghost graphics (Prompt 0028). Local use only: never commit these files.

baby-pac-man/original-frames    the seven ROM patterns, white on transparent
baby-pac-man/monochrome-masks   the same patterns as 1-bit black and white masks
baby-pac-man/color-previews     stock and prompt-0026 colors
pac-man/                        see MISSING_ROMS.txt if it exists
sprite-sheets                   native sheets, and labeled 8x sheets for reference
working-artwork                 yours: the extraction tool never writes here

Frames are 16x16, upright as on the installed monitor. Keep the canvas size and
do not crop, or the position in the game will shift.
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--roms", type=Path, default=ROOT / "roms")
    args = parser.parse_args()
    writer = Writer(args.output.resolve())
    try:
        for name in DIRECTORIES:
            (writer.root / name).mkdir(parents=True, exist_ok=True)
        writer.data("README.txt", README.encode())
        result = {"baby_pac_man": extract_baby(writer, args.roms / "babypac.zip"),
                  "pac_man": extract_pac(writer, sorted(args.roms.glob("*.zip")))}
    except (ExtractionError, OSError, KeyError, zipfile.BadZipFile) as error:
        print(f"0028 extraction error: {error}", file=sys.stderr)
        return 2
    result.update(files_written=writer.written, files_unchanged=writer.unchanged)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
