#!/usr/bin/env python3
"""Prepare the frightened ghost artwork folder and build test ROM sets from it.

prepare  creates the two editable PNGs once, reference art and color previews.
         An existing editable PNG is never changed.
build    makes a ROM set from the current PNGs. Unchanged art reuses its existing
         build; changed art gets the next build number. No build is overwritten.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import shutil
import sys
from typing import Any

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_ghost_artwork as artwork  # noqa: E402
from build_ghost_artwork import ROOT, ArtworkError, colors, graphics, number, rom_remapper  # noqa: E402

SPEC = ROOT / "specs/graphics/0030_frightened_ghosts.json"
REFERENCE = ROOT / "artifacts/graphics/0028-ghost-artwork/pac-man/color-previews"
PREVIEWS = (("frightened", "04-dark-blue", (84, 85, 237)), ("flashing", "0E-gray", (204, 204, 204)))
README = """Frightened ghost artwork (Prompt 0030). Local only: never commit these images.

frightened_frame-1.png, frightened_frame-2.png   edit these two in GIMP
previews/                blue and flashing colors, redrawn by the tool from your two files
reference-pac-man/       original Pac-Man frightened frames, for reference only

Keep 16x16, one solid color, and use transparent pixels for eyes and mouth. The game
supplies the color. The tool never changes your two files.

Redraw previews:  make frightened-ghost-artwork
Build a ROM:      make frightened-ghosts-rom
"""


def load_spec() -> dict[str, Any]:
    return json.loads(SPEC.read_text())


def read_art(folder: Path, spec: dict[str, Any]) -> dict[str, tuple[bytes, Image.Image]]:
    result = {}
    for frame in spec["frames"]:
        data = (folder / frame["file"]).read_bytes()
        try:
            result[frame["file"]] = data, artwork.corrected(data, 0)
        except ArtworkError as error:
            raise ArtworkError(f"{frame['file']}: {error}") from error
    return result


def write_previews(folder: Path, art: dict[str, tuple[bytes, Image.Image]]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    cells = []
    for name, (_, mask) in art.items():
        for state, label, rgb in PREVIEWS:
            image = graphics.paint(mask, [graphics.CLEAR, (*rgb, 255)])
            image.save(folder / f"{Path(name).stem}_{state}_color-{label}.png")
            cells.append(image)
    sheet = Image.new("RGB", (len(cells) * 136 + 8, 144), (32, 32, 32))
    for index, image in enumerate(cells):
        large = image.resize((128, 128), Image.Resampling.NEAREST)
        sheet.paste((0, 0, 0), (index * 136 + 8, 8, index * 136 + 136, 136))
        sheet.paste(large, (index * 136 + 8, 8), large)
    sheet.save(folder / "preview_8x.png")


def prepare(spec: dict[str, Any], folder: Path) -> dict[str, Any]:
    folder.mkdir(parents=True, exist_ok=True)
    created = []
    for frame in spec["frames"]:
        target = folder / frame["file"]
        if not target.exists():
            shutil.copyfile(ROOT / spec["normal_artwork_directory"] / frame["copied_from"], target)
            created.append(frame["file"])
    reference = folder / "reference-pac-man"
    reference.mkdir(exist_ok=True)
    for source in sorted(REFERENCE.glob("frightened-*_frightened_frame-*.png")):
        if not (reference / source.name).exists():
            shutil.copyfile(source, reference / source.name)
    (folder / "README.txt").write_text(README)
    write_previews(folder / "previews", read_art(folder, spec))
    return {"artwork": str(folder), "created": created,
            "kept": [item["file"] for item in spec["frames"] if item["file"] not in created]}


def rom_changes(spec: dict[str, Any], art: dict[str, tuple[bytes, Image.Image]]) -> list[dict[str, Any]]:
    """Build 01's declared changes plus the selector, the color-and-art routine and the two new patterns."""
    semantic = rom_remapper.read_json(colors.SEMANTIC_SPEC)
    original, _, _ = rom_remapper.load_archive(semantic, colors.ARCHIVE)
    # The base build's changes are recomputed from tracked sources, never read from its folder.
    changes, _ = artwork.build_changes(original)
    if rom_remapper.sha256_bytes(artwork.declared_image(spec, original, changes)) != spec["base_output_sha256"]:
        raise ArtworkError("the recomputed base is not the recorded ghost-artwork-build-01")
    def code(name: str, start: int, value: bytes, rationale: str) -> None:
        place = {"cpu": "vidiot_mc6809", "address_space": "program",
                 "start": f"0x{start:04X}", "end_exclusive": f"0x{start + len(value):04X}"}
        changes.append({
            "id": name.lower(), "semantic_symbol": name, "classification": "modified",
            "feature_id": spec["feature_id"], "rationale": rationale, "original": place, "destination": place,
            "expected_hex": original[start - artwork.BASE:start - artwork.BASE + len(value)].hex(),
            "source": {"kind": "inline_hex", "hex": value.hex()}})

    for item in spec["code"]:
        value = bytes.fromhex(item["hex"])
        if len(value) != number(item["end_exclusive"]) - number(item["start"]):
            raise ArtworkError(f"{item['name']} does not match its declared range")
        code(item["name"], number(item["start"]), value, item["rationale"])
    redirect = spec["redirected_calls"]
    old, new = (number(redirect[key]).to_bytes(2, "big") for key in ("from", "to"))
    for state, calls in redirect["calls"].items():
        for call in map(number, calls):
            if original[call - artwork.BASE:call - artwork.BASE + 3] != b"\xbd" + old:
                raise ArtworkError(f"${call:04X} is not the expected call")
            code(f"GHOST_COLOR_CALL_{call:04X}", call + 1, new, f"Ghost color write ({state}) also selects the art.")
    for frame in spec["frames"]:
        changes.append(artwork.pattern_change(
            spec, original, number(frame["pattern"]), art[frame["file"]][1], "ghost_frightened",
            "Tighe's frightened ghost frame in a sprite pattern slot the original never displays."))
    return changes


def choose_output(spec: dict[str, Any], art: dict[str, tuple[bytes, Image.Image]], parent: Path) -> Path:
    """The existing build with identical pixels, or the next unused number."""
    wanted = {name: graphics.sha256(mask.tobytes()) for name, (_, mask) in art.items()}
    for _, path in artwork.numbered_builds(parent, spec["build_prefix"]):
        audit = path / "build_audit.json"
        if audit.exists() and json.loads(audit.read_text()).get("frightened_pixels_sha256") == wanted:
            return path
    return artwork.next_build(parent, spec["build_prefix"], datetime.now().astimezone())


def build(spec: dict[str, Any], folder: Path, parent: Path) -> dict[str, Any]:
    art = read_art(folder, spec)
    output = choose_output(spec, art, parent)
    if output.exists():  # Identical art: the existing build is reused, not rebuilt.
        return {"output_directory": str(output), "status": "unchanged",
                **json.loads((output / "build_audit.json").read_text())}
    built_at = datetime.now().astimezone().isoformat(timespec="seconds")
    extra = {"built_at": built_at, "base_build": spec["base_build"],
             "frightened_pixels_sha256": {name: graphics.sha256(mask.tobytes()) for name, (_, mask) in art.items()}}
    result = artwork.assemble({**spec, "spec_id": output.name}, rom_changes(spec, art),
                              {name: mask for name, (_, mask) in art.items()}, extra, output, colors.ARCHIVE)
    result["pixels"] = {name: {"opaque": sum(mask.tobytes()), "box": mask.getbbox()} for name, (_, mask) in art.items()}
    artwork.record_history(result, built_at, "Frightened ghost artwork")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("prepare", "build"))
    parser.add_argument("--artwork", type=Path, help="other artwork folder (for tests)")
    parser.add_argument("--output-parent", type=Path, default=artwork.EXPERIMENTS)
    args = parser.parse_args()
    try:
        spec = load_spec()
        # prepare fills the local working folder; build uses tracked art unless --artwork is given.
        folder = args.artwork or ROOT / spec["working_artwork_directory" if args.action == "prepare" else "artwork_directory"]
        result = prepare(spec, folder) if args.action == "prepare" else build(spec, folder, args.output_parent.resolve())
    except (ArtworkError, colors.VariableRelocationError, artwork.shared.ExperimentError,
            rom_remapper.SemanticBuildError, OSError) as error:
        parser.exit(2, f"frightened ghost error: {error}\n")
    if args.action == "build":
        result["play"] = (f'cd {ROOT} && mame babypac -rompath "{result["output_directory"]}/mame-roms" '
                          "-window -skip_gameinfo")
    print(json.dumps({key: value for key, value in result.items() if key not in ("members", "changed_bytes")}, indent=2))
    if args.action == "build":
        print(f"\nPlay:\n{result['play']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
