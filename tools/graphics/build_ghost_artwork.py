#!/usr/bin/env python3
"""Build a test ROM set with Tighe's one-color ghost body art and the 0026 colors.

Only pattern bytes, the 0026 color operands and ROM checksum bytes change. The art
is read, never written: corrected copies go into the output directory.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import io
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
from typing import Any

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/semantic"), str(ROOT / "tools/graphics")]
import build_ghost_colors as colors  # noqa: E402
import extract_ghost_graphics as graphics  # noqa: E402
from build_ghost_colors import BASE, number, rom_remapper, shared  # noqa: E402
from build_variable_relocation import publish  # noqa: E402

SPEC = ROOT / "specs/graphics/ghost_artwork_build_01.json"
EXPERIMENTS = ROOT / "artifacts/semantic/experiments"
HISTORY = ROOT / "BUILD_HISTORY.md"
STAMP = "%Y-%m-%d_%H%M"
TABLE = 0xF4C2


class ArtworkError(RuntimeError):
    """The artwork cannot be used as a one-color 16x16 sprite."""


def corrected(data: bytes, shift: int) -> Image.Image:
    """Return a hard-edged 0/1 mask, moved right by ``shift`` without losing pixels."""
    with Image.open(io.BytesIO(data)) as source:
        if source.size != (16, 16):
            raise ArtworkError(f"art must be 16x16, not {source.size}")
        rgba = source.convert("RGBA")
    solid = {pixel[:3] for pixel in zip(*[iter(rgba.tobytes())] * 4) if pixel[3] >= 128}
    if len(solid) != 1:
        raise ArtworkError(f"a TMS9928A sprite needs exactly one color, found {len(solid)}")
    mask = rgba.getchannel("A").point(lambda value: int(value >= 128))
    box = mask.getbbox()
    if box[0] + shift < 0 or box[2] + shift > 16:
        raise ArtworkError("the shift would push pixels off the sprite")
    result = Image.new("L", (16, 16))
    result.paste(mask, (shift, 0))
    return result


def build_changes(original: bytes) -> tuple[list[dict[str, Any]], dict[str, Image.Image]]:
    """The 0026 colors plus Tighe's two body frames, read from tracked artwork."""
    spec = json.loads(SPEC.read_text())
    changes = colors.replacements(rom_remapper.read_json(colors.SPEC), original)
    masks = {}
    for frame in spec["frames"]:
        data = (ROOT / spec["artwork_directory"] / frame["file"]).read_bytes()
        if graphics.sha256(data) != frame["sha256"]:
            raise ArtworkError(f"{frame['file']} has changed; make a new numbered build for it")
        mask = masks[frame["file"]] = corrected(data, frame["shift_right"])
        changes.append(pattern_change(spec, original, number(frame["pattern"]), mask, "ghost_body",
                                      "Tighe's authored ghost body frame in the original sprite pattern slot."))
    return changes, masks


def declared_image(spec: dict[str, Any], original: bytes, changes: list[dict[str, Any]]) -> bytes:
    """The image the changes produce, with checksum bytes, without building."""
    semantic = rom_remapper.read_json(colors.SEMANTIC_SPEC)
    image = bytearray(original)
    for item in changes:
        at = number(item["original"]["start"]) - BASE
        value = bytes.fromhex(item["source"]["hex"])
        image[at:at + len(value)] = value
    for member in semantic["members"]:
        at, size = number(member["image_offset"]), member["size"]
        image[at] = (image[at] + (0xFF - sum(image[at:at + size]))) & 0xFF
    return bytes(image)


def build(output: Path, archive: Path = colors.ARCHIVE) -> dict[str, Any]:
    spec = json.loads(SPEC.read_text())
    semantic = rom_remapper.read_json(colors.SEMANTIC_SPEC)
    rom_remapper.validate_spec(semantic)
    original, _, _ = rom_remapper.load_archive(semantic, archive)
    changes, masks = build_changes(original)
    extra = {"artwork_sha256": {item["file"]: item["sha256"] for item in spec["frames"]}}
    return assemble(spec, changes, masks, extra, output, archive)


def pattern_change(spec: dict[str, Any], original: bytes, pattern: int, mask: Image.Image,
                   symbol: str, rationale: str) -> dict[str, Any]:
    """Replace one 32-byte entry of the original sprite pattern table."""
    start = TABLE + pattern * 8
    place = {"cpu": "vidiot_mc6809", "address_space": "program",
             "start": f"0x{start:04X}", "end_exclusive": f"0x{start + 32:04X}"}
    return {"id": f"{symbol}_pattern_{pattern:02x}", "semantic_symbol": f"{symbol.upper()}_PATTERN_{pattern:02X}",
            "classification": "modified", "feature_id": spec["feature_id"], "rationale": rationale,
            "original": place, "destination": place,
            "expected_hex": original[start - BASE:start - BASE + 32].hex(),
            "source": {"kind": "inline_hex", "hex": graphics.tms_bytes(graphics.landscape(mask)).hex()}}


def numbered_builds(parent: Path, prefix: str) -> list[tuple[int, Path]]:
    """Existing numbered builds, named prefix + number, with or without a date and time."""
    found = []
    for path in parent.glob(prefix + "*"):
        if match := re.fullmatch(re.escape(prefix) + r"(\d+)(_\d{4}-\d{2}-\d{2}_\d{4})?", path.name):
            found.append((int(match[1]), path))
    return sorted(found)


def next_build(parent: Path, prefix: str, now: datetime) -> Path:
    """The next unused number, stamped with the local date and time it was built."""
    number_ = max([0] + [value for value, _ in numbered_builds(parent, prefix)]) + 1
    return parent / f"{prefix}{number_:02d}_{now.strftime(STAMP)}"


def record_history(result: dict[str, Any], built_at: str, note: str) -> None:
    """Append a new build to the committed history. Builds elsewhere, such as tests, are not listed."""
    output = Path(result["output_directory"])
    if result["status"] != "created" or output.parent != EXPERIMENTS:
        return
    stamp = datetime.fromisoformat(built_at).strftime("%Y-%m-%d %H:%M")
    with HISTORY.open("a") as stream:
        stream.write(f"| {stamp} | `{output.name}` | {note} | `{result['output_sha256']}` | "
                     f"`{result['mame_archive_sha256']}` | `patches/{output.name}/` |\n")
    # Distributable patches, checked against the original archive.
    sys.path.insert(0, str(ROOT / "tools/patches"))
    import make_patches
    make_patches.add_build({"id": output.name, "built": stamp, "description": note})


def assemble(spec: dict[str, Any], changes: list[dict[str, Any]], masks: dict[str, Image.Image],
             extra: dict[str, Any], output: Path, archive: Path) -> dict[str, Any]:
    """Add checksum bytes, build through the remapper, check and publish once."""
    semantic = rom_remapper.read_json(colors.SEMANTIC_SPEC)
    original, members, _ = rom_remapper.load_archive(semantic, archive)
    wanted = bytearray(original)
    for item in changes:
        at = number(item["original"]["start"]) - BASE
        value = bytes.fromhex(item["source"]["hex"])
        wanted[at:at + len(value)] = value
    for member in semantic["members"]:
        at, size = number(member["image_offset"]), member["size"]
        change = 0xFF - sum(wanted[at:at + size]) & 0xFF
        if not change:
            continue
        if f"0x{BASE + at:04X}" not in spec["checksum_bytes"]:
            raise ArtworkError(f"{member['socket']}: no reviewed checksum byte")
        wanted[at] = (wanted[at] + change) & 0xFF
        changes.append(colors._replacement(
            spec, BASE + at, original[at], wanted[at], "re-encoded", f"{member['socket']}_CHECKSUM_COMPENSATION",
            "Additive ROM-member checksum byte for the original $E032-$E06D self-test."))

    semantic["profiles"][spec["profile"]] = {
        "inherits": "stock", "description": spec["description"], "planned_features": [],
        "features": sorted({item["feature_id"] for item in changes}), "replacements": changes}
    digest = rom_remapper.sha256_bytes
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".artwork-stage-", dir=output.parent) as work:
        derived = Path(work) / "derived_spec.json"
        derived.write_bytes(rom_remapper.json_bytes(semantic))
        rom_remapper.build_profile(derived, archive, Path(work), spec["profile"], "see build_audit.json")
        stage = Path(work) / spec["profile"]
        stage.chmod(0o755)
        image = (stage / "video_8000.bin").read_bytes()
        if image != bytes(wanted):
            raise ArtworkError("the built image is not the declared one")
        built = {name: (stage / "roms" / name).read_bytes() for name in members}
        if any(sum(data) & 0xFF != 0xFF for data in built.values()):
            raise ArtworkError("a built member does not sum to $FF")
        shutil.copyfile(derived, stage / "derived_spec.json")
        shared._write_mame_archive(archive, stage / "mame-roms/babypac.zip", built)
        (stage / "corrected-artwork").mkdir()
        for name, mask in masks.items():
            graphics.paint(mask, [graphics.CLEAR, graphics.INK]).save(stage / "corrected-artwork" / name)
        audit = {"spec_id": spec["spec_id"], "input_sha256": digest(original), "output_sha256": digest(image),
                 "mame_archive_sha256": digest((stage / "mame-roms/babypac.zip").read_bytes()),
                 **extra,
                 "changed_bytes": [f"0x{BASE + index:04X}" for index, (a, b) in enumerate(zip(original, image)) if a != b],
                 "members": {name: {"sha256": digest(data), "byte_identical": data == members[name]}
                             for name, data in built.items()}}
        (stage / "build_audit.json").write_bytes(rom_remapper.json_bytes(audit))
        status = publish(stage, output)
    return {"output_directory": str(output), "status": status, **audit}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        output = args.output or EXPERIMENTS / json.loads(SPEC.read_text())["spec_id"]
        print(json.dumps(build(output.resolve()), indent=2))
    except (ArtworkError, colors.GhostColorError, colors.VariableRelocationError, shared.ExperimentError,
            rom_remapper.SemanticBuildError, OSError) as error:
        parser.exit(2, f"ghost artwork build error: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
