#!/usr/bin/env python3
"""Copy Tighe's authored artwork from the local working folders into tracked artwork/.

Ghost PNGs are copied byte for byte. A layered maze is rebuilt with only its authored layers,
so the original maze and the ROM-derived guides never enter Git; its merged image and
thumbnail are redrawn from those layers. Working files are only read. Run again after
editing; Git keeps the history of tracked copies.
"""

from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ElementTree
import zipfile

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_maze_graphics as export  # noqa: E402
from extract_ghost_graphics import ROOT, sha256  # noqa: E402

SPEC = ROOT / "specs/graphics/authored_artwork.json"
PROVENANCE = ROOT / "artwork/provenance.json"


def strip_layers(data: bytes, kept: dict[str, str], forbidden: list[str]) -> tuple[bytes, Image.Image, list[str]]:
    """A new OpenRaster document with only the kept layers, top to bottom as before."""
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        root = ElementTree.fromstring(package.read("stack.xml"))
        layers, dropped = [], []
        for item in root.iter("layer"):
            name = item.get("name")
            if name not in kept:
                if name not in forbidden:
                    raise ValueError(f"unknown layer {name!r}: list it as kept or never tracked")
                dropped.append(name)
                continue
            with Image.open(io.BytesIO(package.read(item.get("src")))) as source:
                image = Image.new("RGBA", (int(root.get("w")), int(root.get("h"))))
                image.alpha_composite(source.convert("RGBA"), (int(item.get("x", 0)), int(item.get("y", 0))))
            layers.append((kept[name], image, item.get("visibility", "visible") == "visible"))
    walls = next(image for name, image, _ in layers if name == "Tighe's Walls")
    return export.open_raster(layers[::-1]), walls, dropped  # The writer takes bottom first.


ADDED, REMOVED = "Tighe's added walls", "Tighe's removed walls"


def diff_layers(data: bytes, edited: str, original: str, maze_number: int | None = None) -> tuple[bytes, Image.Image]:
    """A document holding only Tighe's changes to a maze he edited rather than redrew: the
    pixels he added (in his colors) and a mask of the original pixels he removed. The original
    walls come back from the ROM at build time, so they never enter Git."""
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        root = ElementTree.fromstring(package.read("stack.xml"))
        size = (int(root.get("w")), int(root.get("h")))
        images = {}
        for item in root.iter("layer"):
            if item.get("name") in (edited, original):
                with Image.open(io.BytesIO(package.read(item.get("src")))) as source:
                    image = Image.new("RGBA", size)
                    image.alpha_composite(source.convert("RGBA"), (int(item.get("x", 0)), int(item.get("y", 0))))
                images[item.get("name")] = image
    if set(images) != {edited, original}:
        raise ValueError(f"expected layers {edited!r} and {original!r}")
    if maze_number is not None:
        # Dots and energizers painted on the wall layer are dropped, but only if they are exactly
        # the ROM's: the game draws those itself.
        dots = rom_dots(maze_number)
        white = {(x, y) for y in range(size[1]) for x in range(size[0])
                 if images[edited].getpixel((x, y))[3] >= 128 and images[edited].getpixel((x, y))[:3] == (255, 255, 255)}
        if white and white != dots:
            raise ValueError(f"white pixels on the wall layer are not exactly maze {maze_number}'s dots and energizers")
        for point in white:
            images[edited].putpixel(point, (0, 0, 0, 0))
    added, removed = Image.new("RGBA", size), Image.new("RGBA", size)
    for y in range(size[1]):
        for x in range(size[0]):
            new, old = images[edited].getpixel((x, y)), images[original].getpixel((x, y))
            if new[3] >= 128 and (old[3] < 128 or old[:3] != new[:3]):
                added.putpixel((x, y), new[:3] + (255,))
            elif old[3] >= 128 and new[3] < 128:
                removed.putpixel((x, y), (255, 0, 255, 255))
    black = Image.new("RGBA", size, (0, 0, 0, 255))
    return export.open_raster([("black background", black, True), (REMOVED, removed, False), (ADDED, added, True)]), added


def rom_dots(maze_number: int) -> set[tuple[int, int]]:
    """Pellet and energizer pixels of a maze, drawn from the owner-supplied ROM."""
    from build_ghost_artwork import colors, rom_remapper
    original, _, _ = rom_remapper.load_archive(rom_remapper.read_json(colors.SEMANTIC_SPEC), colors.ARCHIVE)
    layers = export.BabyArt(original, json.loads(export.SPEC.read_text()), maze_number, maze_number).layers()
    return {(x, y) for name in ("pellets", "energizers") for y in range(layers[name].height)
            for x in range(layers[name].width) if layers[name].getpixel((x, y))[3] >= 128}


def copy(source: Path, target: Path) -> str:
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists() or target.read_bytes() != source.read_bytes():
        shutil.copyfile(source, target)
        return "copied"
    return "unchanged"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.parse_args()
    spec = json.loads(SPEC.read_text())
    record: dict = {"note": "Source hashes are of the local working files these were copied from.", "files": {}}
    for item in spec["ghosts"] + [spec["palette"]]:
        source = ROOT / item["from"]
        status = copy(source, ROOT / item["to"])
        record["files"][item["to"]] = {"from": item["from"], "source_sha256": sha256(source.read_bytes()),
                                       "sha256": sha256((ROOT / item["to"]).read_bytes()),
                                       **({"note": item["note"]} if "note" in item else {})}
        print(status, item["to"])
    layers = spec["maze_layers"]
    for item in spec["mazes"]:
        source = ROOT / item["from"]
        kept = item.get("kept", layers["kept"])  # a maze may rename or drop layers differently
        forbidden = layers["never_tracked"] + item.get("never_tracked", [])
        if "diff" in item:
            document, walls = diff_layers(source.read_bytes(), item["diff"]["edited"], item["diff"]["original"],
                                          item["diff"].get("drop_rom_dots_of_maze"))
            dropped = [item["diff"]["edited"], item["diff"]["original"], "(and every guide layer)"]
            kept = {ADDED: ADDED, REMOVED: REMOVED, "black background": "black background"}
        else:
            document, walls, dropped = strip_layers(source.read_bytes(), kept, forbidden)
        for path, data in ((ROOT / item["to"], document), (ROOT / item["walls_png"], export.png_bytes(walls))):
            path.parent.mkdir(parents=True, exist_ok=True)
            # Rebuilt archives differ in timestamps only, so compare the layers before rewriting.
            if path.suffix == ".ora" and path.exists() and same_layers(path.read_bytes(), data):
                print("unchanged", path.relative_to(ROOT))
                continue
            if not path.exists() or path.read_bytes() != data:
                path.write_bytes(data)
                print("written", path.relative_to(ROOT))
            else:
                print("unchanged", path.relative_to(ROOT))
        record["files"][item["to"]] = {"from": item["from"], "source_sha256": sha256(source.read_bytes()),
                                       "layers_kept": list(kept.values()), "layers_dropped": dropped,
                                       "reason": item.get("reason", layers["reason"])}
        record["files"][item["walls_png"]] = {"from": f"{item['from']}, " + ("pixels Tighe added" if "diff" in item else "layer Tighe's Walls"),
                                              "sha256": sha256((ROOT / item["walls_png"]).read_bytes())}
    PROVENANCE.write_text(json.dumps(record, indent=2) + "\n")
    return 0


def same_layers(old: bytes, new: bytes) -> bool:
    def pixels(data: bytes) -> list:
        with zipfile.ZipFile(io.BytesIO(data)) as package:
            root = ElementTree.fromstring(package.read("stack.xml"))
            return [(item.get("name"), Image.open(io.BytesIO(package.read(item.get("src")))).convert("RGBA").tobytes())
                    for item in root.iter("layer")]
    return pixels(old) == pixels(new)


if __name__ == "__main__":
    raise SystemExit(main())
