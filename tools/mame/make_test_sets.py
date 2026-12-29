#!/usr/bin/env python3
"""MAME test sets that combine video builds with sound builds, for testing in MAME.

    python3 tools/mame/make_test_sets.py --video BUILD_DIR [...] --sound BUILD_DIR [...]

A video build is any folder with mame-roms/babypac.zip and a manifest.json that records that
archive's SHA-256 (mame_archive_sha256, as the font builds do) or a patches/<build>/manifest.json
(as the DX builds have). A sound build is a sound-build-NN folder; its U29 is checked against
its manifest's output_u29_sha256. Each video x sound pair becomes one set:

    artifacts/semantic/experiments/test-sets-NN_<stamp>/<video>+<sound>/babypac.zip

with every member of the video set except U29, which comes from the sound build. A
manifest.json records every input and output hash. Nothing goes into the repository: the sets
hold complete ROM images.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
EXPERIMENTS = ROOT / "artifacts/semantic/experiments"
PREFIX = "test-sets-"
U29 = "891-12-u29.764"


class SetError(Exception):
    pass


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def video_members(folder: Path) -> dict[str, bytes]:
    archive = folder / "mame-roms/babypac.zip"
    data = archive.read_bytes()
    own = folder / "manifest.json"
    record = json.loads(own.read_text()) if own.exists() else {}
    if "mame_archive_sha256" in record:
        if sha256(data) != record["mame_archive_sha256"]:
            raise SetError(f"{archive} is not the archive {folder.name} recorded")
        with zipfile.ZipFile(archive) as z:
            return {Path(n).name: z.read(n) for n in z.namelist()}
    patch = ROOT / "patches" / folder.name / "manifest.json"
    if not patch.exists():
        raise SetError(f"{folder.name}: no recorded hash to check its archive against")
    expected = {p["filename"]: p["patched_sha256"] for p in json.loads(patch.read_text())["patched"]}
    with zipfile.ZipFile(archive) as z:
        members = {Path(n).name: z.read(n) for n in z.namelist()}
    for name, digest in expected.items():
        if sha256(members[name]) != digest:
            raise SetError(f"{archive}: {name} is not {folder.name}'s")
    return members


def sound_u29(folder: Path) -> bytes:
    record = json.loads((folder / "manifest.json").read_text())
    data = (folder / "roms" / U29).read_bytes()
    if sha256(data) != record["output_u29_sha256"]:
        raise SetError(f"{folder.name}: its U29 is not the one its manifest records")
    return data


def next_folder(parent: Path, now: datetime) -> Path:
    numbers = [int(p.name[len(PREFIX):].split("_")[0]) for p in parent.glob(PREFIX + "*")]
    return parent / f"{PREFIX}{1 + max(numbers, default=0):02d}_{now.strftime('%Y-%m-%d_%H%M')}"


def build(videos: list[Path], sounds: list[Path], parent: Path = EXPERIMENTS) -> dict:
    loaded_video = {v.name: video_members(v) for v in videos}
    loaded_sound = {s.name: sound_u29(s) for s in sounds}
    now = datetime.now().astimezone()
    output = next_folder(parent, now)
    output.mkdir(parents=True)
    sets = []
    for video, members in loaded_video.items():
        if U29 not in members:
            raise SetError(f"{video}: no {U29} in its set")
        for sound, u29 in loaded_sound.items():
            name = f"{video.split('_')[0]}+{sound.split('_')[0]}"
            folder = output / name
            folder.mkdir()
            combined = dict(members) | {U29: u29}
            archive = folder / "babypac.zip"
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
                for member in sorted(combined):
                    info = zipfile.ZipInfo(member, (1996, 12, 24, 23, 32, 0))
                    info.compress_type = zipfile.ZIP_DEFLATED
                    z.writestr(info, combined[member])
            sets.append({"set": name, "video_build": video, "sound_build": sound,
                         "members_sha256": {m: sha256(d) for m, d in sorted(combined.items())},
                         "archive_sha256": sha256(archive.read_bytes())})
    result = {"folder": output.name, "built_at": now.isoformat(timespec="seconds"), "sets": sets}
    (output / "manifest.json").write_text(json.dumps(result, indent=2) + "\n")
    return {"output_directory": str(output), **result}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--video", type=Path, nargs="+", required=True)
    parser.add_argument("--sound", type=Path, nargs="+", required=True)
    args = parser.parse_args()
    try:
        result = build([p.resolve() for p in args.video], [p.resolve() for p in args.sound])
    except (SetError, OSError, KeyError) as error:
        parser.exit(2, f"test sets error: {error}\n")
    for item in result["sets"]:
        print(f'mame babypac -rompath "{result["output_directory"]}/{item["set"]}" -window -skip_gameinfo')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
