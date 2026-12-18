#!/usr/bin/env python3
"""Prepare a local folder for drawing directional ghost eyes, and redraw its previews.

The folder holds eight editable 16x16 body frames (four directions x two wiggle frames) and
four optional returning-eyes frames. Each editable file is created once, as a copy of the
current art, and is never changed afterwards. Previews are redrawn from the files every run.

Everything here is local working art under artifacts/ and is never committed. Nothing is
built into a ROM: directional eyes are a feasibility item (see
docs/design/SINCE_0034_WORK_SUMMARY_2026-12-17.md, section 10).
"""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "artifacts/graphics/directional-eyes-artwork"
BODY = ROOT / "artwork/ghosts/normal/corrected"  # Tighe's approved body frames
BALLY = ROOT / "artifacts/graphics/0028-ghost-artwork/baby-pac-man/original-frames"
PACMAN = ROOT / "artifacts/graphics/0028-ghost-artwork/pac-man/color-previews"
DIRECTIONS = ("right", "down", "left", "up")
# Ghost colors of namco-ai-build-04 in MAME's TMS9928A palette (artwork/palette).
GHOSTS = (("binky", "08-medium-red", (252, 85, 84)), ("pippy", "0D-magenta", (201, 91, 186)),
          ("dinky", "07-cyan", (66, 235, 245)), ("sly", "0A-dark-yellow", (212, 193, 84)))
EYES_COLOR = ("eyes", "0F-white", (255, 255, 255))
README = """Directional ghost eyes. Local only: never commit these images.

Edit in GIMP:
  body_<direction>_frame-1.png, body_<direction>_frame-2.png   8 files
      The ghost body while moving right, down, left or up, two wiggle frames each.
      Each started as a copy of your approved body frame 1 or 2, so all eight
      look the same until you move the eyes.
  returning-eyes/eyes_<direction>.png   4 files, optional
      The eyes that travel home after a ghost is caught. They started as copies
      of the original Bally eyes (pattern $5C), which are the same in every direction.

Rules (the hardware's, not a style choice):
  - 16x16, one solid color plus transparent pixels. The game supplies the color.
  - Eyes are transparent holes; whatever is behind the ghost shows through them.
    A sprite has only one color, so white eyes with blue pupils are not possible.
  - Directions are as seen on the installed portrait monitor: "up" is toward the
    top of the screen, as in the frames you drew before.
  - Moving only the eye pixels and keeping the body outline the same keeps the
    ROM cost lowest; changing the body per direction is allowed but costs more.

reference-pac-man/   Pac-Man's own directional ghosts and returning eyes, for reference.
previews/            your frames in each ghost's color, redrawn from your files:
                     preview_8x.png shows them all at 8x on black: rows are right,
                     down, left, up; columns are Binky, Pippy, Dinky and Sly (frames
                     1 and 2 each), then the returning eyes in white.

Redraw previews and check the files:  make eye-artwork

Nothing is built into a ROM yet: first we must confirm six spare sprite patterns can be
borrowed during play. The tool never changes your files.
"""


def editable() -> list[tuple[Path, Path]]:
    """(working file, the file it starts as) for every editable frame."""
    pairs = []
    for direction in DIRECTIONS:
        for frame, pattern in ((1, "54"), (2, "58")):
            pairs.append((FOLDER / f"body_{direction}_frame-{frame}.png",
                          BODY / f"body_frame-{frame}_pattern-{pattern}.png"))
    for direction in DIRECTIONS:
        pairs.append((FOLDER / "returning-eyes" / f"eyes_{direction}.png", BALLY / "eyes_pattern-5C.png"))
    return pairs


def mask(path: Path) -> tuple[Image.Image, list[str]]:
    """The frame as a 1-bit mask (opaque = drawn), plus problems found."""
    image = Image.open(path).convert("RGBA")
    problems = []
    if image.size != (16, 16):
        problems.append(f"size is {image.size[0]}x{image.size[1]}, not 16x16")
        image = image.crop((0, 0, 16, 16))
    alpha = image.getchannel("A")
    partial = sum(alpha.histogram()[1:255])
    if partial:
        problems.append(f"{partial} partly transparent pixels (counted as drawn if alpha >= 128)")
    pixels = image.load()
    colors = {pixels[x, y][:3] for y in range(16) for x in range(16) if pixels[x, y][3] >= 128}
    if len(colors) > 1:
        problems.append(f"{len(colors)} different colors; the game draws one, so only shape counts")
    return alpha.point(lambda value: 255 if value >= 128 else 0).convert("1"), problems


def paint(shape: Image.Image, rgb: tuple[int, int, int]) -> Image.Image:
    image = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    image.paste((*rgb, 255), (0, 0), shape)
    return image


def previews(frames: dict[Path, Image.Image]) -> None:
    out = FOLDER / "previews"
    out.mkdir(exist_ok=True)
    rows = []
    for direction in DIRECTIONS:
        row = []
        for ghost, label, rgb in GHOSTS:
            for frame in (1, 2):
                shape = frames[FOLDER / f"body_{direction}_frame-{frame}.png"]
                image = paint(shape, rgb)
                image.save(out / f"body_{direction}_frame-{frame}_{ghost}_color-{label}.png")
                row.append(image)
        shape = frames[FOLDER / "returning-eyes" / f"eyes_{direction}.png"]
        image = paint(shape, EYES_COLOR[2])
        image.save(out / f"eyes_{direction}_color-{EYES_COLOR[1]}.png")
        row.append(image)
        rows.append(row)
    cell = 136
    sheet = Image.new("RGB", (len(rows[0]) * cell + 8, len(rows) * cell + 8), (32, 32, 32))
    for y, row in enumerate(rows):
        for x, image in enumerate(row):
            large = image.resize((128, 128), Image.Resampling.NEAREST)
            left, top = x * cell + 8, y * cell + 8
            sheet.paste((0, 0, 0), (left, top, left + 128, top + 128))
            sheet.paste(large, (left, top), large)
    sheet.save(out / "preview_8x.png")


def main() -> int:
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    for _, source in editable():
        if not source.exists():
            print(f"Missing {source.relative_to(ROOT)}; run the 0028 ghost extraction first.", file=sys.stderr)
            return 2
    FOLDER.mkdir(parents=True, exist_ok=True)
    (FOLDER / "returning-eyes").mkdir(exist_ok=True)
    created = 0
    for target, source in editable():
        if not target.exists():  # never overwrite Tighe's work
            shutil.copyfile(source, target)
            created += 1
    reference = FOLDER / "reference-pac-man"
    reference.mkdir(exist_ok=True)
    for name in sorted(PACMAN.glob("red-ghost_body_*.png")) + sorted(PACMAN.glob("returning-eyes_body_*.png")):
        shutil.copyfile(name, reference / name.name)
    (FOLDER / "README.txt").write_text(README)
    frames, problems = {}, 0
    for target, _ in editable():
        frames[target], found = mask(target)
        for problem in found:
            print(f"{target.relative_to(FOLDER)}: {problem}")
            problems += 1
    previews(frames)
    print(f"Folder: {FOLDER}")
    print(f"{created} editable frames created, {len(frames) - created} kept as they were; "
          f"{problems} problems found; previews redrawn.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
