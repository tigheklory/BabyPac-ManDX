#!/usr/bin/env python3
"""Baby Pac-Man DX sound upgrade: make a new sound ROM (U29) from your own ROMs.

    python3 make_sound_rom.py BABYPAC PACMAN [OUTPUT_FOLDER]

BABYPAC  your Baby Pac-Man set 1 (MAME babypac.zip, or a folder of its files). The original
         game or a DX set both work: only the sound ROM U29 is changed.
PACMAN   your Pac-Man ROMs (MAME puckman.zip, a full pacman set, or a folder). Only one
         256-byte chip is read: the sound waveform PROM (pm1-3.1m / 82s126.1m).
OUTPUT   a new folder (default: BabyPacManDX-Sound). It receives 891-12-u29.764 to program
         into a 2764/27C64 EPROM for socket U29, and babypac.zip for MAME.

Needs only Python 3.8 or newer. Your files are only read. Every input is checked by
SHA-256 before anything is written.

What changes (only the sound program in U29):
- The start tune plays at Pac-Man's pitch and speed, with Pac-Man's own bass waveform
  (read from your Pac-Man PROM) and Pac-Man's bass fade.
- The siren no longer stops for each dot: the dot sound is mixed into the siren, as in
  Pac-Man.
All other sounds are Baby Pac-Man's own.
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path
import sys
import zipfile

VERSION = "sound-1"
U29 = "891-12-u29.764"
U29_SHA256 = "8cc9631dfd97bae0f83dedc64a2b9d68cbc81e121b97ef1ae42de27545602f2d"
PROM_SHA256 = "8e723ad91e46ef1a186b2ed3c99a8bf1c571786bc7ceae2b367cbfc80857a394"
PROM_NAMES = ("pm1-3.1m", "82s126.1m")
BABYPAC_FILES = ("891-u2.732", "891-u6.732", "891-16-u09.764", "891-11-u10.764",
                 "891-05-u11.764", "891-06-u12.764", U29)

BASE = 0xE000                      # U29 is decoded at $C000 and mirrored at $E000
E_CLOCK = 3579545 / 4
CENTS = -626.6                     # Baby Pac-Man's tune is 626.6 cents above Pac-Man's
OLD_RATE = E_CLOCK / (72 + 30 / 128)

# Memory layout of the new parts (all free, or used only by the start tune before).
TUNE_TABLE = 0xF600                # replaces the tune's own table ($F600-$F7A7)
BASS_PAGE, MELODY_PAGE, DOT_PAGE = 0xFB, 0xFC, 0xFD
CODE = 0xFE00                      # $FE00-$FFEE
BALANCE = 0xFFEF                   # keeps U29's power-on ROM sum

# Tune.
TUNE_SAMPLES = 210                 # samples per unit; a unit is about one Pac-Man frame
UNIT_EXTRA, ROW_EXTRA = 49, 90     # cycles per unit and per row (measured, sound-build-05)
MELODY_AMP = 63
BASS_RMS_RATIO = 0.92              # bass at note start / melody, as Pac-Man
VSTART, DECAY = 238, 17            # Pac-Man's bass: starts at 14/15, -1/15 per frame
RETRIGGER = {48}                   # half-step where Pac-Man restarts a repeated bass note
ORIGINAL_END = bytes([0x00, 0x0C, 0x00, 0xF7, 0xA8, 0xE9, 0xC0, 0x00, 0x00, 0x00, 0x00, 0x00,
                      0x00, 0xED, 0x64, 0x00, 0x04, 0x00, 0x00, 0x00, 0x00])   # RAM $84-$98
TUNE_PAD = 1

# Siren and dot.
SIREN_CYCLES = 108                 # same as the original siren loop, so the siren is unchanged
DOT_AMP, SIREN_AMP = 76, 49        # peaks; Pac-Man's dot is louder than its siren
DOT_START = 116                    # dot samples at page offsets 116-255 (two passes of 70)
DOT_TABLE = 0xF835                 # Baby Pac-Man's own dot samples (70 bytes)
SIREN_ROWS = {0xF87C: 0xF882, 0xF892: 0xF898}   # entry -> row (normal and second siren)
RAM = {"dpg": 0xB0, "dph": 0xB1, "dstep": 0xB3, "dseg": 0xB5, "toggle": 0xB7,
       "gain": 0xB8, "bias": 0xB9, "tmp": 0xBA, "sflag": 0xBB}


class Stop(Exception):
    pass


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_files(path: Path) -> dict[str, bytes]:
    if path.is_dir():
        return {p.name: p.read_bytes() for p in path.iterdir() if p.is_file() and p.stat().st_size <= 65536}
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as package:
            return {Path(i.filename).name: package.read(i.filename) for i in package.infolist()
                    if not i.is_dir() and i.file_size <= 65536}
    return {path.name: path.read_bytes()}


class Asm:
    """A small MC6803 assembler: bytes, labels and relative branches."""

    def __init__(self, origin: int):
        self.origin, self.code, self.labels, self.fix = origin, bytearray(), {}, []

    def here(self) -> int:
        return self.origin + len(self.code)

    def label(self, name: str):
        self.labels[name] = self.here()

    def op(self, *data: int):
        self.code += bytes(data)

    def ext(self, opcode: int, value):
        self.op(opcode, 0, 0)
        self.fix.append((len(self.code) - 2, value, "abs"))

    def br(self, opcode: int, target: str):
        self.op(opcode, 0)
        self.fix.append((len(self.code) - 1, target, "rel"))

    def resolve(self):
        for at, target, kind in self.fix:
            value = self.labels[target] if isinstance(target, str) else target
            if kind == "abs":
                self.code[at:at + 2] = value.to_bytes(2, "big")
            else:
                offset = value - (self.origin + at + 1)
                if not -128 <= offset <= 127:
                    raise Stop(f"internal error: branch to {target} out of range")
                self.code[at] = offset & 0xFF
        return bytes(self.code)


def tune_code(a: Asm):
    r = RAM
    a.label("tune")
    a.op(0x86, 0x7F); a.op(0x97, 0x02)                     # DAC to the middle, as the original
    a.op(0x4F); a.op(0x5F)
    for address in (0x8A, 0x8C, 0x92, 0x94, 0x8E):
        a.op(0xDD, address)                                # clear phases, steps, volume
    a.ext(0xCE, TUNE_TABLE)                                # LDX #table
    a.op(0x86, DOT_PAGE); a.op(0x97, 0x89)                 # melody page: silent area
    a.op(0x86, BASS_PAGE); a.op(0x97, 0x91)
    a.label("t_row")
    a.op(0xDF, 0x87)                                       # STX $87
    a.op(0xA6, 0x00); a.br(0x27, "t_end")                  # duration 0 ends the tune
    a.op(0x97, 0x84)
    a.op(0xEC, 0x02); a.op(0xDD, 0x8C)                     # melody step
    a.op(0xEC, 0x04); a.op(0xDD, 0x94)                     # bass step
    a.op(0xE6, 0x01)                                       # flags
    a.op(0x86, MELODY_PAGE)
    a.op(0xC5, 0x04); a.br(0x27, "t_note")                 # BITB #4: melody rest?
    a.op(0x4F); a.op(0x97, 0x8A); a.op(0x97, 0x8B)         # rest: phase 0 (silent area)
    a.op(0x86, DOT_PAGE)
    a.label("t_note")
    a.op(0x97, 0x89)
    a.op(0xC5, 0x01); a.br(0x27, "t_notrig")
    a.op(0x86, VSTART); a.op(0x97, 0x8E)                   # bass note starts
    a.label("t_notrig")
    a.op(0xC5, 0x02); a.br(0x27, "t_nooff")
    a.ext(0x7F, 0x008E)                                    # bass off
    a.label("t_nooff")
    a.br(0x8D, "t_bias")
    a.label("t_unit")
    a.op(0xC6, TUNE_SAMPLES); a.op(0xD7, 0x86)
    a.label("t_loop")                                      # 70 cycles per sample
    a.op(0xDC, 0x92); a.op(0xD3, 0x94); a.op(0xDD, 0x92)   # bass phase
    a.op(0xDC, 0x8A); a.op(0xD3, 0x8C); a.op(0xDD, 0x8A)   # melody phase
    a.op(0xDE, 0x91); a.op(0xA6, 0x00)                     # bass sample
    a.op(0xD6, 0x8E); a.op(0x3D)                           # x volume (MUL)
    a.op(0x9B, 0x8F)                                       # + bias
    a.op(0xDE, 0x89); a.op(0xAB, 0x00)                     # + melody (signed)
    a.op(0x97, 0x02)                                       # DAC
    a.ext(0x7A, 0x0086); a.br(0x26, "t_loop")
    a.op(0x96, 0x8E); a.op(0x80, DECAY); a.br(0x24, "t_pos"); a.op(0x4F)
    a.label("t_pos")
    a.op(0x97, 0x8E); a.br(0x8D, "t_bias")
    a.ext(0x7A, 0x0084); a.br(0x26, "t_unit")
    a.op(0xDE, 0x87); a.op(0xC6, 0x06); a.op(0x3A)         # next row (6 bytes)
    a.br(0x20, "t_row")
    a.label("t_bias")                                      # bias = 128 - volume / 2
    a.op(0x96, 0x8E); a.op(0x44); a.op(0x40); a.op(0x8B, 0x80)
    a.op(0x97, 0x8F); a.op(0x39)
    a.label("t_end")
    for i in range(0, len(ORIGINAL_END) - 1, 2):           # RAM as the original tune leaves it
        a.op(0xCC, ORIGINAL_END[i], ORIGINAL_END[i + 1]); a.op(0xDD, 0x84 + i)
    a.op(0x86, ORIGINAL_END[-1]); a.op(0x97, 0x98)
    a.op(0x86, 0x4B); a.op(0x97, 0x02)                     # DAC resting value, as the original
    a.op(*([0x01] * TUNE_PAD))
    a.op(0xD6, 0x08); a.op(0xD6, 0x0D); a.op(0x0E); a.op(0x39)   # the original ending


def siren_code(a: Asm, gains: dict[int, tuple[int, int]]):
    r = RAM
    for entry, (gain, bias) in gains.items():
        a.label(f"s_{entry:04X}")                          # X = the siren's row (set by caller)
        a.op(0x86, gain); a.op(0xC6, bias); a.br(0x20, "s_common")
    a.label("s_common")
    a.op(0x97, r["gain"]); a.op(0xD7, r["bias"])
    a.op(0x86, DOT_PAGE); a.op(0x97, r["dpg"])
    a.op(0x4F); a.op(0x5F); a.op(0xDD, r["dph"]); a.op(0xDD, r["dstep"])
    a.op(0x86, 0x01); a.op(0x97, r["sflag"])               # siren with dot mixing is running
    a.ext(0xBD, 0xF90D)                                    # JSR: the original row loader
    a.label("s_loop")                                      # 108 cycles, as the original
    a.op(0xDC, 0x8A); a.op(0xD3, 0x8C); a.op(0xDD, 0x8A)   # carrier phase
    a.op(0xDC, 0x92); a.op(0xD3, 0x94); a.op(0xDD, 0x92)   # sweep phase
    a.op(0xDE, 0x91); a.op(0xA6, 0x00); a.op(0x9B, 0x8A); a.op(0x97, 0x8A)   # sweep -> carrier
    a.op(0xDE, 0x89); a.op(0xA6, 0x00)                     # siren sample
    a.op(0xD6, r["gain"]); a.op(0x3D); a.op(0x9B, r["bias"]); a.op(0x97, r["tmp"])
    a.op(0xDC, r["dph"]); a.op(0xD3, r["dstep"]); a.op(0xDD, r["dph"])
    a.br(0x25, "s_seg")                                    # BCS: dot segment ended
    a.label("s_back")
    a.op(0xDE, r["dpg"]); a.op(0xE6, 0x00)                 # dot sample (signed, 0 when idle)
    a.op(0x96, r["tmp"]); a.op(0x1B); a.op(0x97, 0x02)     # mix, DAC
    a.ext(0x7C, 0x0086); a.br(0x2A, "s_loop")
    a.op(0x5F); a.op(0xD7, 0x86)                           # every 128 samples, as the original
    a.op(0x96, 0x85); a.op(0x8B, 0x01); a.op(0xD9, 0x84); a.op(0x97, 0x85); a.op(0xD7, 0x84)
    a.op(0xDE, 0x87); a.op(0xA1, 0x01); a.br(0x27, "s_hi"); a.br(0x20, "s_loop")
    a.label("s_hi")
    a.op(0xE1, 0x00); a.br(0x26, "s_loop")
    a.ext(0xBD, 0xF900); a.br(0x20, "s_loop")              # next row (original)
    a.label("s_seg")                                       # next dot segment
    a.op(0xDE, r["dseg"]); a.op(0xEC, 0x00); a.br(0x27, "s_dotend")
    a.op(0xDD, r["dstep"]); a.op(0x08); a.op(0x08); a.op(0xDF, r["dseg"])
    a.op(0xCC, DOT_START, 0x00); a.op(0xDD, r["dph"]); a.br(0x20, "s_back")
    a.label("s_dotend")
    a.op(0x4F); a.op(0x5F); a.op(0xDD, r["dstep"]); a.op(0xDD, r["dph"]); a.br(0x20, "s_back")
    # Takeover (replaces LDS #$00FF at $E1AC, where the dispatcher has accepted a command;
    # A = the internal sound number, the interrupt frame is still on the stack).
    a.label("take")
    a.op(0x81, 0x01); a.br(0x26, "take_go")                # the dot sound?
    a.ext(0x7D, r["sflag"]); a.br(0x26, "dot")             # and the mixing siren is running
    a.label("take_go")
    a.ext(0x7F, r["sflag"]); a.op(0x8E, 0x00, 0xFF); a.ext(0x7E, 0xE1AF)
    a.label("dot")
    a.ext(0x73, r["toggle"]); a.br(0x2A, "dot_b")          # alternate the two dot sounds
    a.ext(0xCE, "seg_a"); a.br(0x20, "dot_set")
    a.label("dot_b")
    a.ext(0xCE, "seg_b")
    a.label("dot_set")
    a.op(0xDF, r["dseg"]); a.op(0xCC, 0xFF, 0xFF); a.op(0xDD, r["dstep"])   # start at once
    a.op(0x3B)                                             # RTI: back into the siren


def dot_segments() -> tuple[list[int], list[int]]:
    unit = SIREN_CYCLES + 30 / 128
    period = lambda n: 21 + 7 * n                          # the original dot loop, cycles
    step = lambda p: round(256 * unit / p)
    a = [step(period(n)) for n in range(9, 0, -1)] + [step(22)]
    b = [step(22)] + [step(period(n)) for n in range(1, 10)]
    return a, b


def build(u29: bytes, prom: bytes) -> bytes:
    if sha(u29) != U29_SHA256:
        raise Stop("U29 (891-12-u29.764) is not the original Baby Pac-Man set 1 sound ROM")
    if sha(prom) != PROM_SHA256:
        raise Stop("the Pac-Man sound PROM does not match")
    rom = bytearray(u29)
    at = lambda address: address - BASE
    byte = lambda address: rom[at(address)]

    # Pages.
    sine = [MELODY_AMP * math.sin(2 * math.pi * i / 256) for i in range(256)]
    melody = bytes(round(x) & 0xFF for x in sine)
    wave = [prom[2 * 32 + i // 8] & 0x0F for i in range(256)]           # Pac-Man waveform 2
    mean = sum(wave) / 256
    centred = [x - mean for x in wave]
    rms = math.sqrt(sum(x * x for x in centred) / 256)
    scale = BASS_RMS_RATIO * (MELODY_AMP / math.sqrt(2)) * 256 / VSTART / rms
    bass = [round(scale * x) for x in centred]
    if max(abs(x) for x in bass) * VSTART / 256 + MELODY_AMP > 126:
        raise Stop("internal error: tune levels would clip")
    dots = [byte(DOT_TABLE + i) for i in range(70)]
    if byte(DOT_TABLE + 70) != 0:
        raise Stop("internal error: unexpected dot table")
    dot = [0] * DOT_START + [round(DOT_AMP * (x - 127.5) / 126.5) for x in dots * 2]
    pages = {BASS_PAGE: bytes(128 + x for x in bass), MELODY_PAGE: melody,
             DOT_PAGE: bytes(x & 0xFF for x in dot)}

    # Siren gain and bias: both sirens' carriers scaled by one gain, so their balance is kept.
    carriers = {entry: byte(row + 2) for entry, row in SIREN_ROWS.items()}
    span = {e: (min(rom[at(p << 8):at(p << 8) + 256]), max(rom[at(p << 8):at(p << 8) + 256]))
            for e, p in carriers.items()}
    peak = max((hi - lo) / 2 for lo, hi in span.values())
    gain = int(SIREN_AMP * 256 / peak)
    gains = {e: (gain, (128 - round((lo + hi) / 2 * gain / 256)) & 0xFF) for e, (lo, hi) in span.items()}
    if SIREN_AMP + DOT_AMP > 126:
        raise Stop("internal error: siren levels would clip")

    # Tune table: Baby Pac-Man's own notes at Pac-Man's key, in Pac-Man frames.
    rows = units = 0
    for address in range(0xF600, 0xF7A8, 8):
        if byte(address + 1):
            rows += 1
            units += (byte(address) << 8 | byte(address + 1)) // 6 * 4
    cycles = units * (TUNE_SAMPLES * 70 + UNIT_EXTRA) + rows * ROW_EXTRA
    rate = units * TUNE_SAMPLES * E_CLOCK / cycles
    factor = 2 ** (CENTS / 1200) * OLD_RATE / rate
    table, half, previous = bytearray(), 0, 0
    for address in range(0xF600, 0xF600 + 8 * rows, 8):
        r = rom[at(address):at(address) + 8]
        duration = (r[0] << 8 | r[1]) // 6
        melody_step, bass_step = r[3] << 8 | r[4], r[6] << 8 | r[7]
        flags = (1 if bass_step and (bass_step != previous or half in RETRIGGER) else 0)
        flags |= (2 if not bass_step else 0) | (4 if not melody_step else 0)
        table += bytes([duration * 4, flags])
        table += round(melody_step * factor).to_bytes(2, "big") + round(bass_step * factor).to_bytes(2, "big")
        previous, half = bass_step, half + duration
    table.append(0)

    # Code.
    seg_a, seg_b = dot_segments()
    a = Asm(CODE)
    tune_code(a)
    siren_code(a, gains)
    for name, steps in (("seg_a", seg_a), ("seg_b", seg_b)):
        a.label(name)
        for s in steps:
            a.op(s >> 8, s & 0xFF)
        a.op(0, 0)
    code = a.resolve()
    if CODE + len(code) > BALANCE:
        raise Stop("internal error: code does not fit")

    # Write: free space must be free; the tune's own table and code may be reused.
    for address, data in [(CODE, code)] + [(p << 8, d) for p, d in pages.items()]:
        if any(x != 0xFF for x in rom[at(address):at(address) + len(data)]):
            raise Stop(f"internal error: ${address:04X} is not free")
        rom[at(address):at(address) + len(data)] = data
    rom[at(TUNE_TABLE):at(TUNE_TABLE) + len(table)] = table
    hooks = {0xF9C4: a.labels["tune"], 0xE1AC: a.labels["take"]}
    hooks.update({entry + 3: a.labels[f"s_{entry:04X}"] for entry in SIREN_ROWS})
    expected = {0xF9C4: b"\x01\x86\x7f", 0xE1AC: b"\x8e\x00\xff",
                0xF87F: b"\x7e\xf9\x5f", 0xF895: b"\x7e\xf9\x5f"}
    for address, target in hooks.items():
        if bytes(rom[at(address):at(address) + 3]) != expected[address]:
            raise Stop(f"internal error: unexpected bytes at ${address:04X}")
        rom[at(address):at(address) + 3] = bytes([0x7E, target >> 8, target & 0xFF])
    if byte(BALANCE) != 0xFF:
        raise Stop("internal error: balance byte is not free")
    rom[at(BALANCE)] = 0
    rom[at(BALANCE)] = (-(sum(rom) + 1)) & 0xFF
    return bytes(rom)


def find(files: dict[str, bytes], wanted: str, names: tuple[str, ...]) -> bytes | None:
    for name in names:
        if name in files and sha(files[name]) == wanted:
            return files[name]
    for data in files.values():
        if len(data) in (256, 8192) and sha(data) == wanted:
            return data
    return None


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0 if len(argv) > 1 else 1
    babypac, pacman = Path(argv[1]), Path(argv[2])
    output = Path(argv[3]) if len(argv) > 3 else Path("BabyPacManDX-Sound")
    try:
        for path in (babypac, pacman):
            if not path.exists():
                raise Stop(f"{path} was not found")
        if output.exists():
            raise Stop(f"{output} already exists; choose a new folder name")
        baby_files = read_files(babypac)
        u29 = find(baby_files, U29_SHA256, (U29,))
        if u29 is None:
            raise Stop(f"{babypac} has no original Baby Pac-Man set 1 sound ROM ({U29})")
        prom = find(read_files(pacman), PROM_SHA256, PROM_NAMES)
        if prom is None:
            raise Stop(f"{pacman} has no Pac-Man sound PROM (pm1-3.1m or 82s126.1m). Use puckman.zip, "
                       "or a Pac-Man set that includes its PROMs")
        new = build(u29, prom)
    except (Stop, OSError, zipfile.BadZipFile) as error:
        print(f"Stopped, nothing was written: {error}", file=sys.stderr)
        return 1
    output.mkdir(parents=True)
    (output / U29).write_bytes(new)
    print(f"Wrote {output / U29}  (SHA-256 {sha(new)})")
    if all(name in baby_files for name in BABYPAC_FILES):
        with zipfile.ZipFile(output / "babypac.zip", "w", zipfile.ZIP_DEFLATED) as package:
            for name in BABYPAC_FILES:
                package.writestr(name, new if name == U29 else baby_files[name])
        print(f"Wrote {output / 'babypac.zip'}  (your set, with the new U29)")
        print(f'MAME: mame babypac -rompath "{output}"')
    print("Program 891-12-u29.764 into a 2764/27C64 EPROM and fit it in socket U29 on the Vidiot "
          "board. Keep your original chip.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
