#!/usr/bin/env python3
"""Developer build of the sound ROM with make_sound_rom.py, into a numbered build folder.

    python3 tools/sound/build_sound.py [--hybrid [MSPACMAN_ZIP]] [BABYPAC_ZIP] [PUCKMAN_ZIP]

Writes artifacts/semantic/experiments/sound-build-NN_<stamp>/ with the new U29, a MAME set
with the original video ROMs (mame-original) and one with DX 1.0 (mame-dx), and a manifest,
and adds a row to BUILD_HISTORY.md.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/sound"), str(ROOT / "patches")]
import apply_patch  # noqa: E402
import make_sound_rom as sound  # noqa: E402

DX_BUILD = "dx-build-14_2026-12-20_1450"
DESCRIPTION = ("Sound: tune at Pac-Man pitch/speed with Pac-Man bass; Pac-Man siren (stage 1), frightened, dot, "
               "fruit, ghost eaten, death and credit sounds via a port of Pac-Man's effect engine; credit pitch "
               "fixed; stack reset where Baby Pac-Man enters a background sound or idle; Pac-Man's eyes sound for 2 s after a ghost eaten, then frightened restarts; U29 only")
HYBRID_DESCRIPTION = ("Sound, hybrid: as the Pac-Man variant, but frightened, eyes and ghost eaten are Ms. Pac-Man's (from u7); sound-build-20 engine; after a ghost eaten, her eyes sound for 2 s, then frightened restarts; "
                      "U29 only")


def main() -> int:
    args = sys.argv[1:]
    ms_fx = None
    description = DESCRIPTION
    if args and args[0] == "--hybrid":
        args.pop(0)
        mspacman = Path(args.pop(0)) if args and args[0].endswith("mspacman.zip") else ROOT / "roms/mspacman.zip"
        ms_fx = sound.find_ms_fx(sound.read_files(mspacman))
        description = HYBRID_DESCRIPTION
    babypac = Path(args[0]) if len(args) > 0 else ROOT / "roms/babypac.zip"
    puckman = Path(args[1]) if len(args) > 1 else ROOT / "roms/puckman.zip"
    files = sound.read_files(babypac)
    pac_files = sound.read_files(puckman)
    prom = sound.find(pac_files, sound.PROM_SHA256, sound.PROM_NAMES)
    new = sound.build(files[sound.U29], prom, sound.find_fx(pac_files), ms_fx)
    with tempfile.TemporaryDirectory() as temp:
        apply_patch.build(DX_BUILD, babypac, Path(temp) / "dx")
        dx_files = {p.name: p.read_bytes() for p in (Path(temp) / "dx/roms").iterdir()}
    stamp = dt.datetime.now().strftime("%Y-%m-%d_%H%M")
    experiments = ROOT / "artifacts/semantic/experiments"
    number = 1 + max([int(p.name.split("_")[0].rsplit("-", 1)[1])
                      for p in experiments.glob("sound-build-*")] or [0])
    name = f"sound-build-{number:02d}_{stamp}"
    folder = experiments / name
    (folder / "roms").mkdir(parents=True)
    (folder / "roms" / sound.U29).write_bytes(new)
    hashes = {}
    for set_name, content in (("mame-original", dict(files)), ("mame-dx", dict(dx_files))):
        content[sound.U29] = new
        (folder / set_name).mkdir()
        target = folder / set_name / "babypac.zip"
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as package:
            for file_name in sound.BABYPAC_FILES:
                package.writestr(file_name, content[file_name])
        hashes[set_name] = sound.sha(target.read_bytes())
    manifest = {"build": name, "built": f"{stamp[:10]} {stamp[11:13]}:{stamp[13:]}",
                "description": description, "variant": "hybrid" if ms_fx else "pacman",
                "script": "tools/sound/make_sound_rom.py",
                "script_version": sound.VERSION, "input_u29_sha256": sound.U29_SHA256,
                "input_prom_sha256": sound.PROM_SHA256, "input_fx_sha256": sound.FX_SHA256,
                "input_ms_fx_sha256": sound.MS_FX_SHA256 if ms_fx else None, "output_u29_sha256": sound.sha(new),
                "dx_video_build": DX_BUILD, "mame_sets_sha256": hashes,
                "bytes_changed": sum(a != b for a, b in zip(files[sound.U29], new))}
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    with open(ROOT / "BUILD_HISTORY.md", "a") as history:
        history.write(f"| {manifest['built']} | `{name}` | {description} | U29 "
                      f"`{manifest['output_u29_sha256']}` | original set `{hashes['mame-original']}` "
                      f"| (not yet) |\n")
    print(f"Built {name}: U29 {manifest['output_u29_sha256']}, {manifest['bytes_changed']} bytes changed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
