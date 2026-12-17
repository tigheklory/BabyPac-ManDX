#!/usr/bin/env python3
"""Write BPS patches and a manifest for each build in specs/patches/builds.json.

Each changed ROM member gets one patch against the original set-1 member. The patches are
then applied to the original archive and must reproduce the preserved build byte for byte.
Builds that are not present locally are skipped and reported; existing patches are kept.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/patches"), str(ROOT / "patches")]
import apply_patch  # noqa: E402
import bps  # noqa: E402

SPEC = ROOT / "specs/patches/builds.json"
BUILDS = ROOT / "artifacts/semantic/experiments"
ORIGINAL = ROOT / "roms/babypac.zip"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def members(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as package:
        return {Path(info.filename).name: package.read(info) for info in package.infolist()}


def write(build: dict, spec: dict, original: dict[str, bytes], output: Path) -> dict:
    built = members(BUILDS / build["id"] / "mame-roms/babypac.zip")
    folder = output / build["id"]
    manifest = {"build": build["id"], "built": build["built"], "description": build["description"],
                "format": "BPS (byuu). Every input and result is also checked by SHA-256.",
                "original_set": [], "patched": [], "unchanged": []}
    files = {}
    for item in spec["original_set"]:
        name, data = item["filename"], original[item["filename"]]
        manifest["original_set"].append({**item, "sha256": sha256(data)})
        if built[name] == data:
            manifest["unchanged"].append(name)
            continue
        patch = bps.create(data, built[name], f"{build['id']} {name}".encode())
        files[f"{name}.bps"] = patch
        manifest["patched"].append({"socket": item["socket"], "filename": name, "patch": f"{name}.bps",
                                    "eprom": f"{item['size'] // 1024} KiB (2764 type, as the original)",
                                    "original_sha256": sha256(data), "patched_sha256": sha256(built[name]),
                                    "patch_sha256": sha256(patch), "bytes_changed": sum(a != b for a, b in zip(data, built[name]))})
    if set(built) != {item["filename"] for item in spec["original_set"]}:
        raise SystemExit(f"{build['id']}: unexpected archive members")
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (folder / name).write_bytes(data)
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def verify(build: str, output: Path) -> None:
    """Apply the written patch to the original archive; require the preserved build exactly."""
    with tempfile.TemporaryDirectory() as directory:
        result = Path(directory) / "out"
        apply_patch.HERE = output
        apply_patch.build(build, ORIGINAL, result)
        made, kept = members(result / "babypac.zip"), members(BUILDS / build / "mame-roms/babypac.zip")
        if made != kept:
            raise SystemExit(f"{build}: patched set differs from the preserved build")
        for name, data in made.items():
            if (result / "roms" / name).read_bytes() != data:
                raise SystemExit(f"{build}: {name} in roms/ differs")


def add_build(build: dict) -> None:
    """Record a new build in the spec and write and verify its patches."""
    spec = json.loads(SPEC.read_text())
    if all(item["id"] != build["id"] for item in spec["builds"]):
        spec["builds"].append(build)
        SPEC.write_text(json.dumps(spec, indent=2) + "\n")
    write(build, spec, members(ORIGINAL), ROOT / "patches")
    verify(build["id"], ROOT / "patches")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "patches")
    args = parser.parse_args()
    spec = json.loads(SPEC.read_text())
    original = members(ORIGINAL)
    for build in spec["builds"]:
        if not (BUILDS / build["id"] / "mame-roms/babypac.zip").exists():
            print(f"skipped {build['id']}: not present locally")
            continue
        manifest = write(build, spec, original, args.output.resolve())
        verify(build["id"], args.output.resolve())
        print(f"{build['id']}: {', '.join(item['socket'] for item in manifest['patched'])} reproduced exactly")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
