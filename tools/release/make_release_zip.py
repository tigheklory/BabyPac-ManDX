#!/usr/bin/env python3
"""Make the downloadable release zip in Releases/ from a build's patch folder.

    python3 tools/release/make_release_zip.py ORIGINAL_BABYPAC_ZIP

The zip holds README.txt (Releases/README.md without its download section), CHECKSUMS.txt
and the four BPS patches. No ROM data goes into it. The original set is read only to
check it against the manifest and to compute the checksums of the originals and of the
finished files; every patched result must match the manifest's SHA-256. The zip is written
reproducibly: fixed dates and file order.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "patches"))
from apply_patch import bps_apply  # noqa: E402

VERSION = "1.0"
BUILD = "dx-build-14_2026-12-20_1450"
NAME = f"BabyPacManDX-v{VERSION}"
DATE = (2026, 12, 20, 0, 0, 0)
RELEASES = ROOT / "Releases"


def sums(data: bytes, crc: bool = True) -> list[str]:
    lines = []
    if crc:
        lines.append(f"  CRC32   {zlib.crc32(data):08x}")
    lines += [
        f"  MD5     {hashlib.md5(data).hexdigest()}",
        f"  SHA-1   {hashlib.sha1(data).hexdigest()}",
        f"  SHA-256 {hashlib.sha256(data).hexdigest()}",
    ]
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("original", type=Path, help="your original babypac.zip (set 1)")
    args = parser.parse_args()

    folder = ROOT / "patches" / BUILD
    manifest = json.loads((folder / "manifest.json").read_text())
    with zipfile.ZipFile(args.original) as package:
        listed = {Path(info.filename).name: info.filename for info in package.infolist()}
        originals = {item["filename"]: package.read(listed[item["filename"]]) for item in manifest["original_set"]}
    for item in manifest["original_set"]:
        if hashlib.sha256(originals[item["filename"]]).hexdigest() != item["sha256"]:
            raise SystemExit(f"{item['filename']} is not the verified original")

    patches, finished = {}, {}
    for item in manifest["patched"]:
        patches[item["patch"]] = (folder / item["patch"]).read_bytes()
        if hashlib.sha256(patches[item["patch"]]).hexdigest() != item["patch_sha256"]:
            raise SystemExit(f"{item['patch']} does not match the manifest")
        finished[item["filename"]] = bps_apply(originals[item["filename"]], patches[item["patch"]])
        if hashlib.sha256(finished[item["filename"]]).hexdigest() != item["patched_sha256"]:
            raise SystemExit(f"{item['filename']}: patched result does not match the manifest")

    out = [
        f"Baby Pac-Man DX {VERSION} checksums",
        f"Build {BUILD}",
        "",
        "1. ORIGINAL FILES (Baby Pac-Man set 1, MAME babypac). Yours must match.",
        "",
    ]
    changed = {item["filename"]: item for item in manifest["patched"]}
    for item in manifest["original_set"]:
        note = "patched" if item["filename"] in changed else "not changed, used as is"
        out.append(f"{item['filename']}  ({item['socket']}, {item['size']} bytes, {note})")
        out += sums(originals[item["filename"]]) + [""]
    out += [
        "2. PATCH FILES (in the patches folder of this zip).",
        "   A BPS file ends with its own CRC32, so the CRC32 of every BPS file is the same",
        "   constant (2144df1c). It is not listed; use MD5, SHA-1 or SHA-256 instead.",
        "",
    ]
    for item in manifest["patched"]:
        out.append(f"patches/{item['patch']}  ({len(patches[item['patch']])} bytes)")
        out += sums(patches[item["patch"]], crc=False) + [""]
    out += ["3. FINISHED FILES (after patching). These are DX " + VERSION + ".", ""]
    for item in manifest["patched"]:
        out.append(f"{item['filename']}  ({item['socket']}, 8192 bytes)")
        out += sums(finished[item["filename"]]) + [""]
    checksums = "\n".join(out).rstrip() + "\n"

    readme_md = (RELEASES / "README.md").read_text()
    for name, data in list(originals.items()) + list(finished.items()):
        if name in changed and f"`{zlib.crc32(data):08x}`" not in readme_md:
            raise SystemExit(f"README.md does not show the CRC32 of {name}")
    readme = re.sub(r"\n## Download\n.*?(?=\n## )", "\n", readme_md, flags=re.S)
    readme = readme.replace("[patches/README.md](../patches/README.md)",
                            "patches/README.md in the project on GitHub")

    entries = [("README.txt", readme.replace("\n", "\r\n").encode()),
               ("CHECKSUMS.txt", checksums.replace("\n", "\r\n").encode())]
    entries += [(f"patches/{name}", data) for name, data in patches.items()]
    target = RELEASES / f"{NAME}.zip"
    with zipfile.ZipFile(target, "w") as package:
        for name, data in entries:
            info = zipfile.ZipInfo(f"{NAME}/{name}", DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            package.writestr(info, data)
    (RELEASES / "CHECKSUMS.txt").write_text(checksums)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    (RELEASES / f"{NAME}.zip.sha256").write_text(f"{digest}  {NAME}.zip\n")
    print(f"Wrote {target.relative_to(ROOT)} ({target.stat().st_size} bytes), SHA-256 {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
