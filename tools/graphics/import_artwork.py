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
        document, walls, dropped = strip_layers(source.read_bytes(), layers["kept"], layers["never_tracked"])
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
                                       "layers_kept": list(layers["kept"].values()), "layers_dropped": dropped,
                                       "reason": layers["reason"]}
        record["files"][item["walls_png"]] = {"from": f"{item['from']}, layer Tighe's Walls",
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
