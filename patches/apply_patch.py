#!/usr/bin/env python3
"""Make a Baby Pac-Man DX ROM set from your own original Baby Pac-Man set-1 ROMs.

Needs only Python 3.8 or newer: no other software. Your original files are only read.

    python3 patches/apply_patch.py --list
    python3 patches/apply_patch.py BUILD ORIGINAL OUTPUT_FOLDER

ORIGINAL is your babypac.zip or a folder holding the seven set-1 ROM files. Every input
and every result is checked against SHA-256 values in the build's manifest.json; any
mismatch stops the tool before anything is written. OUTPUT_FOLDER must not exist yet.
It receives babypac.zip for MAME and roms/ with one file per EPROM.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile
import zlib

HERE = Path(__file__).resolve().parent


class PatchError(RuntimeError):
    pass


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def bps_apply(source: bytes, patch: bytes) -> bytes:
    """Apply a BPS patch (byuu's format), checking its three CRC32 values."""
    if patch[:4] != b"BPS1" or len(patch) < 16:
        raise PatchError("not a BPS patch")
    if zlib.crc32(patch[:-4]) != int.from_bytes(patch[-4:], "little"):
        raise PatchError("the patch file is damaged")
    if zlib.crc32(source) != int.from_bytes(patch[-12:-8], "little"):
        raise PatchError("this patch is for a different source ROM")
    position = 4

    def number() -> int:
        nonlocal position
        value, shift = 0, 1
        while True:
            byte = patch[position]
            position += 1
            value += (byte & 0x7F) * shift
            if byte & 0x80:
                return value
            shift <<= 7
            value += shift

    if number() != len(source):
        raise PatchError("this patch is for a different source size")
    target = bytearray()
    size = number()
    metadata = number()
    position += metadata  # skipped
    source_at = target_at = 0
    while position < len(patch) - 12:
        data = number()
        action, length = data & 3, (data >> 2) + 1
        if action == 0:  # source read
            target += source[len(target):len(target) + length]
        elif action == 1:  # target read
            target += patch[position:position + length]
            position += length
        else:
            offset = number()
            offset = -(offset >> 1) if offset & 1 else offset >> 1
            if action == 2:  # source copy
                source_at += offset
                target += source[source_at:source_at + length]
                source_at += length
            else:  # target copy, may overlap
                target_at += offset
                for _ in range(length):
                    target.append(target[target_at])
                    target_at += 1
    if len(target) != size or zlib.crc32(target) != int.from_bytes(patch[-8:-4], "little"):
        raise PatchError("the patched result is wrong")
    return bytes(target)


def read_original(path: Path, manifest: dict) -> dict[str, bytes]:
    names = [item["filename"] for item in manifest["original_set"]]
    if path.is_dir():
        found = {name: (path / name).read_bytes() for name in names if (path / name).exists()}
    else:
        with zipfile.ZipFile(path) as package:
            listed = {Path(info.filename).name: info.filename for info in package.infolist()}
            found = {name: package.read(listed[name]) for name in names if name in listed}
    for item in manifest["original_set"]:
        data = found.get(item["filename"])
        if data is None:
            raise PatchError(f"{item['filename']} ({item['socket']}) is missing from {path}")
        if sha256(data) != item["sha256"]:
            raise PatchError(f"{item['filename']} is not the verified original set-1 file")
    return found


def build(name: str, original: Path, output: Path) -> dict:
    folder = HERE / name
    manifest = json.loads((folder / "manifest.json").read_text())
    if output.exists():
        raise PatchError(f"{output} already exists; choose a new folder")
    files = read_original(original, manifest)
    result = dict(files)
    for item in manifest["patched"]:
        data = bps_apply(files[item["filename"]], (folder / item["patch"]).read_bytes())
        if sha256(data) != item["patched_sha256"]:
            raise PatchError(f"{item['filename']}: result does not match the expected SHA-256")
        result[item["filename"]] = data
    (output / "roms").mkdir(parents=True)
    for item in manifest["original_set"]:
        (output / "roms" / item["filename"]).write_bytes(result[item["filename"]])
    with zipfile.ZipFile(output / "babypac.zip", "w", zipfile.ZIP_DEFLATED) as package:
        for item in manifest["original_set"]:
            package.writestr(item["filename"], result[item["filename"]])
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("build", nargs="?")
    parser.add_argument("original", nargs="?", type=Path)
    parser.add_argument("output", nargs="?", type=Path)
    parser.add_argument("--list", action="store_true", help="list the available builds")
    args = parser.parse_args()
    if args.list or not args.build:
        for path in sorted(HERE.glob("*/manifest.json")):
            item = json.loads(path.read_text())
            print(f"{path.parent.name:45} {item['built']:17} {item['description']}")
        return 0
    if not (args.original and args.output):
        parser.error("give BUILD, ORIGINAL and OUTPUT_FOLDER")
    try:
        manifest = build(args.build, args.original, args.output)
    except (PatchError, OSError, zipfile.BadZipFile, KeyError) as error:
        print(f"Stopped, nothing usable was written: {error}", file=sys.stderr)
        return 1
    print(f"Built {args.build} in {args.output}")
    print("Replace these EPROMs on the Vidiot board:")
    for item in manifest["patched"]:
        print(f"  {item['socket']:4} {item['filename']}  ({item['eprom']})")
    print(f'MAME: mame babypac -rompath "{args.output}"')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
