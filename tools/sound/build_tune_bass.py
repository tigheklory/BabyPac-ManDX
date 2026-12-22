#!/usr/bin/env python3
"""Build U29 with the start tune at Pac-Man's pitch and speed and a fuller, fading bass.

    python3 tools/sound/build_tune_bass.py [ORIGINAL_BABYPAC_ZIP] [--pad N]

Follows sound-build-04 (tools/sound/build_tune_up.py). Only U29 changes. Instead of patching
the original two-voice player, the start tune ($F9C4) jumps to a new player at $FB00:

- Same notes as Baby Pac-Man's own table ($F600), moved to Pac-Man's key (-626.6 cents).
- Timing in units of one Pac-Man frame: 211 samples of 70 cycles each, plus the unit step.
  A half-step is 4 units.
- Bass: an original 256-sample waveform (harmonics 1-8 in the proportions in BASS_HARMONICS,
  strongest at the octave), with a volume envelope. Each bass note starts at VSTART and
  falls by DECAY per unit (one of Pac-Man's 16 volume steps per frame). The bass starts at
  about 0.9 of the melody's loudness, like Pac-Man's (Baby Pac-Man's own: 0.58, no fade).
- Melody: a sine page of amplitude MELODY_AMP; rests use a flat (silent) page.
- Per sample: out = 128 + melody + bass x volume / 256, with the DC offset of the volume
  removed by a bias recomputed each unit, so the fade does not click.
- At the end, RAM $84-$98 and the DAC are set to the values the original tune leaves, then the
  original ending runs, so the sounds after the tune are unchanged.

Pages: $FC00 bass, $FD00 melody, $FE00 flat. Code at $FB00. New table at $F600.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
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
OLD_RATE = E_CLOCK / (72 + 30 / 128)
CENTS = -626.6
OLD_TABLE, NEW_TABLE, CODE = 0xF600, 0xF600, 0xFB00
BASS_PAGE, MELODY_PAGE, FLAT_PAGE = 0xFC, 0xFD, 0xFE
SAMPLE_CYCLES = 70
PACMAN_FRAME = E_CLOCK / 60.606
MELODY_AMP = 50
BASS_HARMONICS = [0.45, 1.0, 0.55, 0.40, 0.26, 0.20, 0.14, 0.10]  # own design
BASS_RMS_RATIO = 0.90          # bass at note start / melody (Pac-Man measured: 0.92)
VSTART, DECAY = 238, 17        # 14/15 of full; one 15th per unit
RETRIGGER = {48}               # half-steps where a repeated bass note starts again
# End state of the original tune, RAM $84-$98 (runtime observation, MAME).
ORIGINAL_END = bytes([0x00, 0x0C, 0x00, 0xF7, 0xA8, 0xE9, 0xC0, 0x00, 0x00, 0x00, 0x00, 0x00,
                      0x00, 0xED, 0x64, 0x00, 0x04, 0x00, 0x00, 0x00, 0x00])   # $84 ... $98
assert len(ORIGINAL_END) == 0x98 - 0x84 + 1
# Extra cycles measured in MAME (sound-build-05): about 49 per unit, about 90 per new row.
UNIT_EXTRA, ROW_EXTRA = 49, 90
DESCRIPTION = ("Sound: start tune at Pac-Man's pitch and speed, fuller fading bass "
               "(own waveform); U29 only")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Asm:
    """A tiny MC6803 assembler for the few instructions used here."""

    def __init__(self, origin: int):
        self.origin, self.code, self.labels, self.fix = origin, bytearray(), {}, []

    def here(self) -> int:
        return self.origin + len(self.code)

    def label(self, name: str):
        self.labels[name] = self.here()

    def op(self, *data: int):
        self.code += bytes(data)

    def word(self, opcode: int, value: int):
        self.op(opcode, value >> 8, value & 0xFF)

    def branch(self, opcode: int, target: str):
        self.op(opcode, 0)
        self.fix.append((len(self.code) - 1, target))

    def done(self) -> bytes:
        for at, target in self.fix:
            offset = self.labels[target] - (self.origin + at + 1)
            if not -128 <= offset <= 127:
                raise SystemExit(f"branch to {target} out of range")
            self.code[at] = offset & 0xFF
        return bytes(self.code)


def player(samples: int, pad: int) -> tuple[bytes, int]:
    a = Asm(CODE)
    a.label("start")
    a.op(0x86, 0x7F); a.op(0x97, 0x02)                 # LDAA #$7F; STAA $02 (as original)
    a.op(0x4F); a.op(0x5F)                             # CLRA; CLRB
    for address in (0x8A, 0x8C, 0x92, 0x94, 0x8E):
        a.op(0xDD, address)                            # STD
    a.word(0xCE, NEW_TABLE)                            # LDX #table
    a.op(0x86, FLAT_PAGE); a.op(0x97, 0x89)            # melody page = flat
    a.op(0x86, BASS_PAGE); a.op(0x97, 0x91)            # bass page
    a.label("row")
    a.op(0xDF, 0x87)                                   # STX $87
    a.op(0xA6, 0x00); a.branch(0x27, "end")            # LDAA 0,X; BEQ end
    a.op(0x97, 0x84)                                   # STAA $84 (units left)
    a.op(0xA6, 0x02); a.op(0x97, 0x89)                 # melody page
    a.op(0xEC, 0x03); a.op(0xDD, 0x8C)                 # LDD 3,X; STD $8C (melody step)
    a.op(0xEC, 0x05); a.op(0xDD, 0x94)                 # LDD 5,X; STD $94 (bass step)
    a.op(0xE6, 0x01)                                   # LDAB 1,X (flags)
    a.op(0xC5, 0x01); a.branch(0x27, "notrig")         # BITB #1; BEQ
    a.op(0x86, VSTART); a.op(0x97, 0x8E)               # volume = VSTART
    a.label("notrig")
    a.op(0xC5, 0x02); a.branch(0x27, "nooff")          # BITB #2; BEQ
    a.word(0x7F, 0x008E)                               # CLR $008E (bass off)
    a.label("nooff")
    a.branch(0x8D, "bias")                             # BSR bias
    a.label("unit")
    a.op(0xC6, samples); a.op(0xD7, 0x86)              # LDAB #n; STAB $86
    a.label("loop")                                    # 70 cycles per sample
    a.op(0xDC, 0x92); a.op(0xD3, 0x94); a.op(0xDD, 0x92)   # bass phase += step
    a.op(0xDC, 0x8A); a.op(0xD3, 0x8C); a.op(0xDD, 0x8A)   # melody phase += step
    a.op(0xDE, 0x91); a.op(0xA6, 0x00)                 # LDX $91; LDAA 0,X (bass sample)
    a.op(0xD6, 0x8E); a.op(0x3D)                       # LDAB $8E; MUL
    a.op(0x9B, 0x8F)                                   # ADDA $8F (bias)
    a.op(0xDE, 0x89); a.op(0xAB, 0x00)                 # LDX $89; ADDA 0,X (melody)
    a.op(0x97, 0x02)                                   # STAA $02 (DAC)
    a.word(0x7A, 0x0086); a.branch(0x26, "loop")       # DEC $0086; BNE loop
    a.op(0x96, 0x8E); a.op(0x80, DECAY)                # LDAA $8E; SUBA #decay
    a.branch(0x24, "pos"); a.op(0x4F)                  # BCC; CLRA
    a.label("pos")
    a.op(0x97, 0x8E); a.branch(0x8D, "bias")           # STAA $8E; BSR bias
    a.word(0x7A, 0x0084); a.branch(0x26, "unit")       # DEC $0084; BNE unit
    a.op(0xDE, 0x87); a.op(0xC6, 0x07); a.op(0x3A)     # LDX $87; LDAB #7; ABX
    a.branch(0x20, "row")
    a.label("bias")                                    # bias = 128 - amp - volume/2
    a.op(0x96, 0x8E); a.op(0x44); a.op(0x40)           # LDAA $8E; LSRA; NEGA
    a.op(0x8B, (128 - MELODY_AMP) & 0xFF)              # ADDA #
    a.op(0x97, 0x8F); a.op(0x39)                       # STAA $8F; RTS
    a.label("end")
    for i in range(0, len(ORIGINAL_END) - 1, 2):       # RAM $84-$97 as the original leaves it
        a.word(0xCC, ORIGINAL_END[i] << 8 | ORIGINAL_END[i + 1]); a.op(0xDD, 0x84 + i)
    a.op(0x86, ORIGINAL_END[-1]); a.op(0x97, 0x98)     # $98
    a.op(0x86, 0x4B); a.op(0x97, 0x02)                 # DAC resting value 75
    a.op(*([0x01] * pad))                              # NOPs: idle-loop phase
    a.op(0xD6, 0x08); a.op(0xD6, 0x0D); a.op(0x0E); a.op(0x39)  # original ending
    code = a.done()
    unit_cycles = (4 + 5 + 4) * 2 + 4 + 4 + 3 + 10 + 3 + 4 + 4 + 3 + 6 + 3
    assert unit_cycles == SAMPLE_CYCLES
    return code, a.labels["start"]


def pages(rom: bytes) -> dict[int, bytes]:
    melody = bytes(round(MELODY_AMP + MELODY_AMP * math.sin(2 * math.pi * i / 256)) for i in range(256))
    wave = [sum(h * math.sin(2 * math.pi * (k + 1) * i / 256) for k, h in enumerate(BASS_HARMONICS))
            for i in range(256)]
    rms = math.sqrt(sum(x * x for x in wave) / 256)
    melody_rms = MELODY_AMP / math.sqrt(2)
    scale = BASS_RMS_RATIO * melody_rms * 256 / VSTART / rms
    bass = [round(scale * x) for x in wave]
    if max(abs(x) for x in bass) * VSTART / 256 + MELODY_AMP > 126:
        raise SystemExit("bass and melody would clip")
    return {BASS_PAGE: bytes(128 + x for x in bass), MELODY_PAGE: melody,
            FLAT_PAGE: bytes([MELODY_AMP]) * 256}


def new_table(rom: bytes, rate: float) -> bytes:
    at = lambda a: a - BASE
    factor = 2 ** (CENTS / 1200) * OLD_RATE / rate
    out, a, half, prev_bass = bytearray(), OLD_TABLE, 0, 0
    while rom[at(a) + 1]:
        r = rom[at(a):at(a) + 8]
        duration = (r[0] << 8 | r[1]) // 6
        melody, bass = r[3] << 8 | r[4], r[6] << 8 | r[7]
        flags = 0
        if bass and (bass != prev_bass or half in RETRIGGER):
            flags |= 1
        if not bass:
            flags |= 2
        out += bytes([duration * 4, flags, MELODY_PAGE if melody else FLAT_PAGE])
        out += round(melody * factor).to_bytes(2, "big") + round(bass * factor).to_bytes(2, "big")
        prev_bass, half, a = bass, half + duration, a + 8
    out.append(0)
    if len(out) > 0xF7A8 - OLD_TABLE:
        raise SystemExit("table too long")
    return bytes(out)


def build(rom: bytes, pad: int) -> tuple[bytes, dict]:
    samples = round((PACMAN_FRAME - UNIT_EXTRA) / SAMPLE_CYCLES)
    rows, units = 53, 256
    cycles = units * (samples * SAMPLE_CYCLES + UNIT_EXTRA) + rows * ROW_EXTRA
    rate = units * samples * E_CLOCK / cycles          # mean sample rate, for the pitch
    code, start = player(samples, pad)
    out = bytearray(rom)
    at = lambda a: a - BASE
    table = new_table(rom, rate)
    for address, data in [(CODE, code)] + [(p << 8, d) for p, d in pages(rom).items()]:
        if any(b != 0xFF for b in out[at(address):at(address) + len(data)]):
            raise SystemExit(f"${address:04X} is not free")
        out[at(address):at(address) + len(data)] = data
    out[at(NEW_TABLE):at(NEW_TABLE) + len(table)] = table
    out[at(0xF9C4):at(0xF9C4) + 3] = bytes([0x7E, start >> 8, start & 0xFF])   # JMP new player
    balance = 0xFFEF
    out[at(balance)] = 0
    out[at(balance)] = (-(sum(out) + 1)) & 0xFF
    assert (sum(out) + 1) & 0xFF == 0
    unit = samples * SAMPLE_CYCLES + UNIT_EXTRA
    info = {"samples_per_unit": samples, "sample_rate_hz": rate, "unit_ms": unit / E_CLOCK * 1000,
            "pacman_frame_ms": 1000 / 60.606, "code_bytes": len(code), "table_bytes": len(table),
            "pad_nops": pad}
    return bytes(out), info


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("original", nargs="?", type=Path, default=ROOT / "roms/babypac.zip")
    parser.add_argument("--pad", type=int, default=1)
    args = parser.parse_args()
    with zipfile.ZipFile(args.original) as package:
        files = {Path(i.filename).name: package.read(i.filename) for i in package.infolist()}
    if sha(files[U29]) != U29_SHA256:
        raise SystemExit("U29 is not the verified original")
    new_u29, info = build(files[U29], args.pad)
    with tempfile.TemporaryDirectory() as temp:
        apply_patch.build("dx-build-14_2026-12-20_1450", args.original, Path(temp) / "dx")
        dx_files = {p.name: p.read_bytes() for p in (Path(temp) / "dx/roms").iterdir()}
    stamp = dt.datetime.now().strftime("%Y-%m-%d_%H%M")
    experiments = ROOT / "artifacts/semantic/experiments"
    number = 1 + max([int(p.name.split("_")[0].rsplit("-", 1)[1]) for p in experiments.glob("sound-build-*")] or [0])
    name = f"sound-build-{number:02d}_{stamp}"
    folder = experiments / name
    (folder / "roms").mkdir(parents=True)
    (folder / "roms" / U29).write_bytes(new_u29)
    hashes = {}
    for set_name, content in (("mame-original", dict(files)), ("mame-dx", dict(dx_files))):
        content[U29] = new_u29
        (folder / set_name).mkdir()
        with zipfile.ZipFile(folder / set_name / "babypac.zip", "w", zipfile.ZIP_DEFLATED) as package:
            for file_name in sorted(content):
                package.writestr(file_name, content[file_name])
        hashes[set_name] = sha((folder / set_name / "babypac.zip").read_bytes())
    manifest = {"build": name, "built": f"{stamp[:10]} {stamp[11:13]}:{stamp[13:]}",
                "description": DESCRIPTION, "input_u29_sha256": U29_SHA256,
                "output_u29_sha256": sha(new_u29), "mame_sets_sha256": hashes,
                "bytes_changed": sum(x != y for x, y in zip(files[U29], new_u29)), **info}
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    with open(ROOT / "BUILD_HISTORY.md", "a") as history:
        history.write(f"| {manifest['built']} | `{name}` | {DESCRIPTION} | U29 `{manifest['output_u29_sha256']}` "
                      f"| original set `{hashes['mame-original']}` | (not yet) |\n")
    print(f"Built {name}: {manifest['bytes_changed']} bytes changed; {json.dumps(info)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
