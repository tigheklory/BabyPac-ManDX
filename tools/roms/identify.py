#!/usr/bin/env python3
"""Identify local files against the non-copyrightable MAME ROM metadata."""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys
import zipfile
import zlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "analysis" / "roms" / "manifest.json"


def hashes_stream(stream) -> dict[str, str | int]:
    crc = 0
    sha1 = hashlib.sha1()
    sha256 = hashlib.sha256()
    size = 0
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        size += len(block)
        crc = zlib.crc32(block, crc)
        sha1.update(block)
        sha256.update(block)
    return {
        "size": size,
        "crc32": f"{crc & 0xffffffff:08x}",
        "sha1": sha1.hexdigest(),
        "sha256": sha256.hexdigest(),
    }


def hashes(path: pathlib.Path) -> dict[str, str | int]:
    with path.open("rb") as stream:
        return hashes_stream(stream)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("path", nargs="?", default=ROOT / "roms" / "original")
    args = parser.parse_args()
    base = pathlib.Path(args.path)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    expected = {}
    for revision in manifest["revisions"]:
        for rom in revision["roms"]:
            expected.setdefault((rom["size"], rom["sha1"]), []).append(
                f'{revision["set"]}:{rom["socket"]}:{rom["filename"]}'
            )

    files = sorted(
        path for path in base.rglob("*")
        if path.is_file()
        and not path.name.endswith(":Zone.Identifier")
        and path.suffix.lower() not in {".md", ".txt"}
    ) if base.exists() else []
    if not files:
        print(f"No ROM files found under {base}")
        return 1

    unmatched = 0
    for path in files:
        if path.suffix.lower() == ".zip":
            with zipfile.ZipFile(path) as archive:
                members = [item for item in archive.infolist() if not item.is_dir()]
                for member in members:
                    with archive.open(member) as stream:
                        digest = hashes_stream(stream)
                    matches = expected.get((digest["size"], digest["sha1"]), [])
                    state = ", ".join(matches) if matches else "UNRECOGNIZED"
                    unmatched += not bool(matches)
                    print(f"{path}!{member.filename}\n  {state}\n  size={digest['size']}"
                          f" crc32={digest['crc32']} sha1={digest['sha1']}"
                          f" sha256={digest['sha256']}")
            continue
        digest = hashes(path)
        matches = expected.get((digest["size"], digest["sha1"]), [])
        state = ", ".join(matches) if matches else "UNRECOGNIZED"
        unmatched += not bool(matches)
        print(f"{path}\n  {state}\n  size={digest['size']} crc32={digest['crc32']}"
              f" sha1={digest['sha1']} sha256={digest['sha256']}")
    return 2 if unmatched else 0


if __name__ == "__main__":
    sys.exit(main())
