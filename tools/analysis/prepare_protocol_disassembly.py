#!/usr/bin/env python3
"""Prepare verified, temporary Baby Pac-Man set-1 images for F9DASM.

The original archive is read-only input.  Derived images are deliberately
written outside the repository by default and must not be committed.
"""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import zipfile


ARCHIVE_SHA256 = "e9048fce81fb549e6bf9e8d8cedc72619b1f4f48cb5ea93f4b511aa5505cfb09"
MEMBERS = {
    "891-16-u09.764": "b80e79a5661d4cef39d6956d216b47646814a79d0e1aff111033681b91cc9810",
    "891-11-u10.764": "ec0986073df17adcb9a38a77a9d5e7a8294def9b0144adaa14942335a145e379",
    "891-05-u11.764": "dbf6327e882b3c764225c09fa4ab1f5a783ab7cda87da0eba0f2be8e3d0a9852",
    "891-06-u12.764": "3addad9cbcdc90534633bb4c18bd84795d370b4b5451166d448037f0663e04dc",
    "891-12-u29.764": "8cc9631dfd97bae0f83dedc64a2b9d68cbc81e121b97ef1ae42de27545602f2d",
    "891-u2.732": "18208e4c9a72bd24d5922bb3f7cf1d7330eadb76da9d05b48b66423e1ecae954",
    "891-u6.732": "878a53d418a33d998c75d921c2ca8ab938bd0bb1715743838de0890854df7ac2",
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, default=Path("roms/babypac.zip"))
    parser.add_argument("--output", type=Path, default=Path("/tmp/bpdx-0001-disassembly"))
    args = parser.parse_args()

    archive_bytes = args.archive.read_bytes()
    actual_archive = sha256(archive_bytes)
    if actual_archive != ARCHIVE_SHA256:
        raise SystemExit(f"archive SHA-256 mismatch: {actual_archive}")

    args.output.mkdir(parents=True, exist_ok=True)
    if any(args.output.iterdir()):
        raise SystemExit(f"output directory is not empty: {args.output}")

    with zipfile.ZipFile(args.archive) as rom_zip:
        roms = {}
        for name, expected in MEMBERS.items():
            data = rom_zip.read(name)
            actual = sha256(data)
            if actual != expected:
                raise SystemExit(f"member SHA-256 mismatch for {name}: {actual}")
            roms[name] = data

    video = b"".join(
        roms[name]
        for name in (
            "891-16-u09.764",
            "891-11-u10.764",
            "891-05-u11.764",
            "891-06-u12.764",
        )
    )
    (args.output / "video_8000.bin").write_bytes(video)

    u2 = roms["891-u2.732"]
    u6 = roms["891-u6.732"]
    (args.output / "mpu_u2_upper.bin").write_bytes(u2[0x800:0x1000])
    (args.output / "mpu_u6_upper.bin").write_bytes(u6[0x800:0x1000])
    (args.output / "mpu_u6_full.bin").write_bytes(u6)

    print(f"verified archive {actual_archive}")
    print(f"wrote temporary inputs to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
