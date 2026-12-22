#!/usr/bin/env python3
"""Build a sound ROM (U29) with the start tune tuned to Pac-Man's pitch and speed.

    python3 tools/sound/build_tune_up.py [ORIGINAL_BABYPAC_ZIP]

Only U29 (891-12-u29.764, MC6803 sound program) changes. See
docs/design/START_TUNE_COMPARISON.md for the analysis. Changes:

- $FA08-$FA09: NOP NOP (4 cycles) -> PSHX PULX (9 cycles). The tune's sample loop goes from
  72 to 77 cycles, so the step is 132.6 ms instead of 124.0 ms (Pac-Man: 132.0 ms).
- The 53 rows of the note table at $F600: both voices' 16-bit increments rescaled to the
  new sample rate and transposed by -626.6 cents (measured against Pac-Man in MAME).
- $FA5E (the tune's ending) jumps to a 27-byte ending at $FB00 that first sets the voice
  phases, the last bass increment ($8A:$8B, $92:$93, $94:$95) and the DAC to the values the
  original tune leaves, so the output after the tune is bit-identical to the original's.
- One free byte at $FFEF rebalances U29's power-on ROM sum (all bytes + 1 = 0 mod 256).

Writes a numbered build folder under artifacts/semantic/experiments/ with the new U29, a
MAME set with the original video ROMs and one with the DX 1.0 video ROMs, and a manifest.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "patches"))
import apply_patch  # noqa: E402

U29 = "891-12-u29.764"
U29_SHA256 = "8cc9631dfd97bae0f83dedc64a2b9d68cbc81e121b97ef1ae42de27545602f2d"
BASE = 0xE000
E_CLOCK = 3579545 / 4
OLD_CYCLES, NEW_CYCLES = 72, 77      # sample loop; +30 cycles every 128 samples
CENTS = -626.6
TABLE, ROW = 0xF600, 8
LOOP_FILL = 0xFA08
BALANCE = 0xFFEF                     # free ($FF) byte in $FAFE-$FFEF
TUNE_END, ENDING = 0xFA5E, 0xFB00
# End state of the original tune (runtime observation, MAME): $8A:$8B = $C000,
# $92:$93 = $6400, $94:$95 = $0400, and the DAC left at 75 ($4B). Then the original ending:
# LDB $08, LDB $0D, CLI, RTS. The two NOPs make the DAC write 9 cycles (a multiple of the
# 3-cycle idle loop), so the next command is taken at the same idle-loop phase as before.
ENDING_CODE = bytes.fromhex("CCC000DD8A" "CC6400DD92" "CC0400DD94" "864B9702" "0101" "D608D60D0E39")
DX_BUILD = "dx-build-14_2026-12-20_1450"
DESCRIPTION = ("Sound: start tune at Pac-Man's pitch (-626.6 cents) and step (132.6 ms); "
               "U29 only")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def rate(cycles: int) -> float:
    return E_CLOCK / (cycles + 30 / 128)


def tune_up(rom: bytes) -> tuple[bytes, list[dict]]:
    out = bytearray(rom)
    at = lambda a: a - BASE
    if out[at(LOOP_FILL):at(LOOP_FILL) + 2] != b"\x01\x01":
        raise SystemExit("unexpected bytes at $FA08")
    out[at(LOOP_FILL):at(LOOP_FILL) + 2] = b"\x3c\x38"   # PSHX, PULX
    factor = 2 ** (CENTS / 1200) * rate(OLD_CYCLES) / rate(NEW_CYCLES)
    rows, a = [], TABLE
    while out[at(a) + 1]:
        for offset in (3, 6):
            old = out[at(a) + offset] << 8 | out[at(a) + offset + 1]
            new = round(old * factor)
            out[at(a) + offset:at(a) + offset + 2] = new.to_bytes(2, "big")
            rows.append({"address": f"${a + offset:04X}", "old": old, "new": new})
        a += ROW
    if out[at(TUNE_END):at(TUNE_END) + 6] != bytes.fromhex("D608D60D0E39"):
        raise SystemExit("unexpected bytes at $FA5E")
    if any(b != 0xFF for b in out[at(ENDING):at(ENDING) + len(ENDING_CODE)]):
        raise SystemExit("ending area is not free")
    out[at(TUNE_END):at(TUNE_END) + 3] = bytes([0x7E, ENDING >> 8, ENDING & 0xFF])  # JMP
    out[at(ENDING):at(ENDING) + len(ENDING_CODE)] = ENDING_CODE
    if out[at(BALANCE)] != 0xFF:
        raise SystemExit("balance byte is not free")
    out[at(BALANCE)] = 0
    out[at(BALANCE)] = (-(sum(out) + 1)) & 0xFF
    if (sum(out) + 1) & 0xFF:
        raise SystemExit("ROM sum not balanced")
    return bytes(out), rows


def main() -> int:
    original = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "roms/babypac.zip"
    with zipfile.ZipFile(original) as package:
        names = {Path(i.filename).name: i.filename for i in package.infolist()}
        files = {Path(n).name: package.read(n) for n in names.values()}
    if sha(files[U29]) != U29_SHA256:
        raise SystemExit("U29 is not the verified original")
    new_u29, rows = tune_up(files[U29])

    with tempfile.TemporaryDirectory() as temp:
        dx = Path(temp) / "dx"
        apply_patch.build(DX_BUILD, original, dx)
        dx_files = {p.name: p.read_bytes() for p in (dx / "roms").iterdir()}

    stamp = dt.datetime.now().strftime("%Y-%m-%d_%H%M")
    experiments = ROOT / "artifacts/semantic/experiments"
    number = 1 + max([int(p.name.split("_")[0].rsplit("-", 1)[1])
                      for p in experiments.glob("sound-build-*")] or [0])
    name = f"sound-build-{number:02d}_{stamp}"
    folder = experiments / name
    (folder / "roms").mkdir(parents=True)
    (folder / "roms" / U29).write_bytes(new_u29)
    sets = {"mame-original": dict(files), "mame-dx": dict(dx_files)}
    hashes = {}
    for set_name, content in sets.items():
        content[U29] = new_u29
        (folder / set_name).mkdir()
        target = folder / set_name / "babypac.zip"
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as package:
            for file_name in sorted(content):
                package.writestr(file_name, content[file_name])
        hashes[set_name] = sha(target.read_bytes())
    manifest = {
        "build": name,
        "built": stamp.replace("_", " ")[:-2] + ":" + stamp[-2:],
        "description": DESCRIPTION,
        "input_u29_sha256": sha(files[U29]),
        "output_u29_sha256": sha(new_u29),
        "dx_video_build": DX_BUILD,
        "mame_sets_sha256": hashes,
        "sample_rate_hz": {"old": rate(OLD_CYCLES), "new": rate(NEW_CYCLES)},
        "step_ms": {"old": 12 * (128 * OLD_CYCLES + 30) / E_CLOCK * 1000,
                    "new": 12 * (128 * NEW_CYCLES + 30) / E_CLOCK * 1000},
        "changes": [{"address": "$FA08", "old": "01 01", "new": "3C 38"},
                    {"address": "$FA5E", "old": "D6 08 D6", "new": "7E FB 00"},
                    {"address": "$FB00", "old": f"FF x{len(ENDING_CODE)}", "new": ENDING_CODE.hex(" ").upper()},
                    {"address": f"${BALANCE:04X}", "old": "FF", "new": f"{new_u29[BALANCE - BASE]:02X}"}],
        "increments": rows,
        "bytes_changed": sum(a != b for a, b in zip(files[U29], new_u29)),
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    with open(ROOT / "BUILD_HISTORY.md", "a") as history:
        history.write(f"| {manifest['built']} | `{name}` | {DESCRIPTION} | U29 "
                      f"`{manifest['output_u29_sha256']}` | original set "
                      f"`{hashes['mame-original']}` | (not yet) |\n")
    print(f"Built {name}: U29 {manifest['output_u29_sha256']}, {manifest['bytes_changed']} bytes changed")
    for set_name in sets:
        print(f'  mame babypac -rompath "{folder / set_name}"')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
