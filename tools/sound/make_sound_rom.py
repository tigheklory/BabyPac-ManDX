#!/usr/bin/env python3
"""Baby Pac-Man DX sound upgrade: make a new sound ROM (U29) from your own ROMs.

    python3 make_sound_rom.py BABYPAC PACMAN [OUTPUT_FOLDER]

BABYPAC  your Baby Pac-Man set 1 (MAME babypac.zip, or a folder of its files). The original
         game or a DX set both work: only the sound ROM U29 is changed.
PACMAN   your Pac-Man ROMs: MAME puckman.zip, a full pacman set, or a folder. Two things are
         read: the sound waveform PROM (pm1-3.1m / 82s126.1m) and the sound effect table in
         the last program ROM (pm1_prg8.6p / pacman.6j).
OUTPUT   a new folder (default: BabyPacManDX-Sound). It receives 891-12-u29.764 to program
         into a 2764/27C64 EPROM for socket U29, and babypac.zip for MAME.

Needs only Python 3.8 or newer. Your files are only read. Every input is checked by
SHA-256 before anything is written.

What changes (only the sound program in U29):
- The start tune plays at Pac-Man's pitch and speed, with Pac-Man's bass waveform and fade.
- Eating dots makes Pac-Man's dot sound, mixed into the siren: the siren no longer stops.
- The frightened-ghost sound is Pac-Man's.
All other sounds are Baby Pac-Man's own.
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path
import sys
import zipfile

VERSION = "sound-2"
U29 = "891-12-u29.764"
U29_SHA256 = "8cc9631dfd97bae0f83dedc64a2b9d68cbc81e121b97ef1ae42de27545602f2d"
PROM_SHA256 = "8e723ad91e46ef1a186b2ed3c99a8bf1c571786bc7ceae2b367cbfc80857a394"
PROM_NAMES = ("pm1-3.1m", "82s126.1m")
FX_SHA256 = "54df8b9c4ae402dd6f0f8d5b507566c7ad08df218e0f763a12369578b9e15e81"  # $3B30-$3BBF
FX_NAMES = (("pm1_prg8.6p", 0x330), ("pacman.6j", 0xB30))
BABYPAC_FILES = ("891-u2.732", "891-u6.732", "891-16-u09.764", "891-11-u10.764",
                 "891-05-u11.764", "891-06-u12.764", U29)

BASE = 0xE000                      # U29 is decoded at $C000 and mirrored at $E000
E_CLOCK = 3579545 / 4
FRAME = round(E_CLOCK / 60.606)    # one Pac-Man frame in 6803 cycles
CENTS = -626.6                     # Baby Pac-Man's tune is 626.6 cents above Pac-Man's
OLD_RATE = E_CLOCK / (72 + 30 / 128)

# Memory (all free, or used only by the start tune before).
TUNE_TABLE = 0xF600                # the tune's own table area ($F600-$F7A7)
DATA = 0xF740                      # after the new tune table
BASS_PAGE, MELODY_PAGE, DOT_PAGE = 0xFB, 0xFC, 0xFD
CODE = 0xFE00                      # $FE00-$FFEE
CODE2 = 0xF9C7                     # the old tune player, $F9C7-$FA63
CODE2_END = 0xFA64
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

# Siren (entry $F87C) and frightened sound (entry $F892): Pac-Man's, each with Pac-Man's dot.
SIREN_ENTRY, FRIGHT_ENTRY = 0xF87C, 0xF892
PAC_CYCLES, PAC_SAMPLES = 78, 32
PAC_UNIT = PAC_SAMPLES * PAC_CYCLES + 55   # cycles per 32 samples, frame tick included (measured, sound-build-13)
WSG_SCALE = 0.75                   # Pac-Man voice level: (sample - 7.5) x volume x this
DOT_EFFECTS = (0x3B80, 0x3B88)     # voice 3 effects 0 and 1 (the two halves of the dot sound)
SIREN_EFFECT, FRIGHT_EFFECT = 0x3B40, 0x3B68   # voice 2 effects 0 (first siren) and 5

RAM = {"dpg": 0xB0, "dph": 0xB1, "dstep": 0xB3, "dptr": 0xB5, "toggle": 0xB7,
       "fwp": 0xB8, "tmp": 0xBA, "sflag": 0xBB, "dreq": 0xBC, "ftime": 0xBD,
       "fph": 0xBF, "fstep": 0xC1, "fptr": 0xC3, "cnt": 0xC5, "dtab_a": 0xC6, "dtab_b": 0xC8,
       "fstart": 0xCA}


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
    """A small MC6803 assembler: sections, labels and relative branches."""

    def __init__(self):
        self.sections, self.labels, self.fix = [], {}, []
        self.org(0)

    def org(self, origin: int):
        self.sections.append([origin, bytearray()])

    @property
    def code(self) -> bytearray:
        return self.sections[-1][1]

    def here(self) -> int:
        return self.sections[-1][0] + len(self.code)

    def label(self, name: str):
        self.labels[name] = self.here()

    def op(self, *data: int):
        self.code.extend(bytes(data))

    def ext(self, opcode: int, value):
        self.op(opcode, 0, 0)
        self.fix.append((len(self.sections) - 1, len(self.code) - 2, value, "abs"))

    def br(self, opcode: int, target: str):
        self.op(opcode, 0)
        self.fix.append((len(self.sections) - 1, len(self.code) - 1, target, "rel"))

    def resolve(self) -> list[tuple[int, bytes]]:
        for section, at, target, kind in self.fix:
            origin, code = self.sections[section]
            value = self.labels[target] if isinstance(target, str) else target
            if kind == "abs":
                code[at:at + 2] = value.to_bytes(2, "big")
            else:
                offset = value - (origin + at + 1)
                if not -128 <= offset <= 127:
                    raise Stop(f"internal error: branch to {target} out of range")
                code[at] = offset & 0xFF
        return [(origin, bytes(code)) for origin, code in self.sections if code]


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



def dot_code(a: Asm):
    r = RAM
    a.label("dot_idle")                                    # dot voice silent
    a.op(0x4F); a.op(0x5F); a.op(0xDD, r["dstep"]); a.op(0xDD, r["dph"]); a.op(0xDD, r["dptr"])
    a.op(0x86, MELODY_PAGE); a.op(0x97, r["dpg"]); a.op(0x39)
    a.label("dot_frame")                                   # once per Pac-Man frame
    a.op(0x96, r["dreq"]); a.br(0x27, "df_cont")
    a.ext(0x7F, r["dreq"]); a.op(0xDE, r["dtab_a"]); a.op(0x81, 0x01); a.br(0x27, "df_new")
    a.op(0xDE, r["dtab_b"])
    a.label("df_new")
    a.op(0xDF, r["dptr"]); a.op(0x86, DOT_PAGE); a.op(0x97, r["dpg"])
    a.label("df_cont")
    a.op(0xDE, r["dptr"]); a.br(0x27, "df_ret")            # idle
    a.op(0xEC, 0x00); a.op(0x81, 0xFF); a.br(0x27, "dot_idle")   # end of the effect
    a.op(0xDD, r["dstep"]); a.op(0x08); a.op(0x08); a.op(0xDF, r["dptr"])
    a.label("df_ret")
    a.op(0x39)
    # Takeover (replaces LDS #$00FF at $E1AC; A = internal sound number; interrupt frame on
    # the stack). The dot sound, while one of the new engines runs, is mixed instead.
    a.label("take")
    a.op(0x81, 0x01); a.br(0x26, "take_go")
    a.ext(0x7D, r["sflag"]); a.br(0x26, "dot")
    a.label("take_go")
    a.ext(0x7F, r["sflag"]); a.op(0x8E, 0x00, 0xFF); a.ext(0x7E, 0xE1AF)
    a.label("dot")
    a.ext(0x73, r["toggle"]); a.br(0x2B, "dot_1")          # alternate the two halves (wa, ka)
    a.op(0x86, 0x02); a.br(0x20, "dot_set")
    a.label("dot_1")
    a.op(0x86, 0x01)
    a.label("dot_set")
    a.op(0x97, r["dreq"]); a.op(0x3B)                      # RTI


def tick_code(a: Asm):
    r = RAM
    a.label("tick_d")                                      # D = cycles since the last tick
    a.op(0xD3, r["ftime"]); a.op(0x83, FRAME >> 8, FRAME & 0xFF)   # ADDD ftime; SUBD #frame
    a.br(0x25, "tick_keep")
    a.op(0xDD, r["ftime"]); a.op(0x0C); a.op(0x39)         # a new frame: C = 0
    a.label("tick_keep")
    a.op(0xC3, FRAME >> 8, FRAME & 0xFF); a.op(0xDD, r["ftime"]); a.op(0x39)   # C = 1


def pac_code(a: Asm):
    """Pac-Man's background sound (siren or frightened) on one voice, the dot on another."""
    r = RAM
    for name, sequence in (("pac_siren", "s"), ("pac_fright", "f")):
        a.label(name)
        a.ext(0xCE, sequence + "loop"); a.op(0xDF, r["fstart"])
        a.ext(0xCE, sequence + "seq"); a.ext(0xCC, sequence + "wave"); a.br(0x20, "pac_start")
    a.label("pac_start")
    a.op(0xDD, r["fwp"]); a.op(0xDF, r["fptr"])
    a.ext(0xBD, "dot_idle")
    a.ext(0xCE, "dp_a"); a.op(0xDF, r["dtab_a"]); a.ext(0xCE, "dp_b"); a.op(0xDF, r["dtab_b"])
    a.op(0x4F); a.op(0x5F); a.op(0xDD, r["fph"]); a.op(0xDD, r["fstep"])
    a.op(0xCC, (FRAME - 1) >> 8, (FRAME - 1) & 0xFF); a.op(0xDD, r["ftime"])
    a.op(0x86, 0x01); a.op(0x97, r["sflag"])
    a.label("p_unit")
    a.op(0x86, PAC_SAMPLES); a.op(0x97, r["cnt"])
    a.op(0xCC, PAC_UNIT >> 8, PAC_UNIT & 0xFF); a.ext(0xBD, "tick_d")
    a.br(0x25, "p_loop")                                   # no new frame
    a.ext(0xBD, "dot_frame")
    a.op(0xDE, r["fptr"]); a.op(0xEC, 0x00); a.op(0x81, 0xFF); a.br(0x26, "p_set")
    a.op(0xDE, r["fstart"]); a.op(0xEC, 0x00)              # the effect loops
    a.label("p_set")
    a.op(0xDD, r["fstep"]); a.op(0x08); a.op(0x08); a.op(0xDF, r["fptr"])
    a.label("p_loop")                                      # 78 cycles
    a.op(0xDC, r["fph"]); a.op(0xD3, r["fstep"]); a.op(0xDD, r["fph"])
    a.op(0x96, r["fph"]); a.op(0x44); a.op(0x44); a.op(0x44)   # 32-sample index
    a.op(0xDE, r["fwp"]); a.op(0x16); a.op(0x3A); a.op(0xA6, 0x00)
    a.op(0x97, r["tmp"])
    a.op(0xDC, r["dph"]); a.op(0xD3, r["dstep"]); a.op(0xDD, r["dph"])
    a.op(0xDE, r["dpg"]); a.op(0xE6, 0x00)
    a.op(0x96, r["tmp"]); a.op(0x1B); a.op(0x8B, 0x80); a.op(0x97, 0x02)
    a.ext(0x7A, r["cnt"]); a.br(0x26, "p_loop")
    a.br(0x20, "p_unit")


def pacman_effect(table: bytes, address: int, frames: int = 400) -> list[float]:
    """Pac-Man's effect engine ($2DEE) for one effect: the voice frequency (Hz) per frame."""
    d = list(table[address - 0x3B30:address - 0x3B30 + 8])
    ix = {3 + i: d[i] for i in range(8)}
    count, current, flag, out = ix[6] & 0x7F, ix[4], 0, []
    for _ in range(frames):
        count -= 1
        if count == 0:
            if ix[8]:
                ix[8] -= 1
                if ix[8] == 0:
                    break
            count = ix[6] & 0x7F
            skip = False
            if ix[6] & 0x80:
                ix[5] = (-ix[5]) & 0xFF
                old = flag & 1
                flag |= 1
                if old == 0:
                    skip = True
                else:
                    flag &= ~1
            if not skip:
                ix[4] = (ix[4] + ix[7]) & 0xFF
                current = ix[4]
        current = (current + ix[5]) & 0xFF
        out.append((current << ((ix[3] & 0x70) >> 4)) * 96000 / 65536)
    return out


def effect_info(table: bytes, address: int) -> tuple[int, int, bool]:
    d = table[address - 0x3B30:address - 0x3B30 + 8]
    return d[0] & 7, d[6] & 0x0F, d[5] == 0                 # waveform, volume, endless


def steps(hz: list[float], rate: float) -> list[int]:
    return [min(0xFEFF, round(f * 65536 / rate)) for f in hz]


def wave_values(prom: bytes, number: int, volume: int) -> list[int]:
    return [round(WSG_SCALE * ((prom[number * 32 + i] & 0x0F) - 7.5) * volume) for i in range(32)]

def build(u29: bytes, prom: bytes, fx: bytes) -> bytes:
    if sha(u29) != U29_SHA256:
        raise Stop("U29 (891-12-u29.764) is not the original Baby Pac-Man set 1 sound ROM")
    if sha(prom) != PROM_SHA256:
        raise Stop("the Pac-Man sound PROM does not match")
    if sha(fx) != FX_SHA256:
        raise Stop("the Pac-Man sound effect table does not match")
    rom = bytearray(u29)
    at = lambda address: address - BASE
    byte = lambda address: rom[at(address)]

    # Tune pages.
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

    # Pac-Man's siren, frightened and dot sounds, read from the owner's Pac-Man ROMs.
    dot_wave, dot_volume, _ = effect_info(fx, DOT_EFFECTS[0])
    if effect_info(fx, DOT_EFFECTS[1])[:2] != (dot_wave, dot_volume):
        raise Stop("internal error: unexpected Pac-Man dot effects")
    dot = wave_values(prom, dot_wave, dot_volume)
    rate = PAC_SAMPLES * E_CLOCK / PAC_UNIT
    sequences, waves = {}, {}
    for name, effect in (("s", SIREN_EFFECT), ("f", FRIGHT_EFFECT)):
        number, volume, endless = effect_info(fx, effect)
        if not endless:
            raise Stop("internal error: unexpected Pac-Man background effect")
        waves[name + "wave"] = wave_values(prom, number, volume)
        cycle = pacman_effect(fx, effect, 400)            # a first pass, then a steady loop
        intro, period = next((o, n) for o in range(0, 60) for n in range(1, 61)
                             if cycle[o + n:o + 2 * n] == cycle[o:o + n] == cycle[o + 2 * n:o + 3 * n])
        sequences[name + "seq"] = steps(cycle[:intro], rate)
        sequences[name + "loop"] = steps(cycle[intro:intro + period], rate) + [0xFFFF]
    dot_peak = max(abs(x) for x in dot)
    if any(max(abs(x) for x in w) + dot_peak > 126 for w in waves.values()):
        raise Stop("internal error: levels would clip")
    sequences["dp_a"], sequences["dp_b"] = (steps(pacman_effect(fx, e), rate) + [0xFFFF] for e in DOT_EFFECTS)
    pages = {BASS_PAGE: bytes(128 + x for x in bass), MELODY_PAGE: melody,
             DOT_PAGE: bytes(dot[i // 8] & 0xFF for i in range(256))}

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
    if TUNE_TABLE + len(table) > DATA:
        raise Stop("internal error: tune table too long")

    # Code and data.
    a = Asm()
    a.org(CODE)
    tune_code(a)
    dot_code(a)
    tick_code(a)
    for name, values in waves.items():                     # 32-sample signed waveforms
        a.label(name)
        a.op(*(x & 0xFF for x in values))
    a.org(CODE2)
    pac_code(a)
    a.org(DATA)
    for name, values in sequences.items():
        if a.here() + 2 * len(values) > 0xF7A8 and a.sections[-1][0] == DATA:
            main = next(code for origin, code in a.sections if origin == CODE)
            a.org(CODE + len(main))                        # the rest after the main code
        a.label(name)
        for v in values:
            a.op(v >> 8, v & 0xFF)
    blocks = a.resolve()
    limits = {CODE: BALANCE, CODE2: CODE2_END, DATA: 0xF7A8}
    for origin, data in blocks:
        limit = limits.get(origin, BALANCE)
        if origin + len(data) > limit:
            raise Stop(f"internal error: block at ${origin:04X} does not fit")

    for address, data in [(p << 8, d) for p, d in pages.items()] + [b for b in blocks if b[0] >= CODE]:
        if any(x != 0xFF for x in rom[at(address):at(address) + len(data)]):
            raise Stop(f"internal error: ${address:04X} is not free")
    for address, data in [(p << 8, d) for p, d in pages.items()] + blocks:
        rom[at(address):at(address) + len(data)] = data
    rom[at(TUNE_TABLE):at(TUNE_TABLE) + len(table)] = table
    hooks = {0xF9C4: a.labels["tune"], 0xE1AC: a.labels["take"],
             SIREN_ENTRY + 3: a.labels["pac_siren"], FRIGHT_ENTRY + 3: a.labels["pac_fright"]}
    expected = {0xF9C4: b"\x01\x86\x7f", 0xE1AC: b"\x8e\x00\xff",
                0xF87F: b"\x7e\xf9\x5f", 0xF895: b"\x7e\xf9\x5f"}
    for address, target in hooks.items():
        if bytes(u29[at(address):at(address) + 3]) != expected[address]:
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


def find_fx(files: dict[str, bytes]) -> bytes | None:
    for name, offset in FX_NAMES:
        if name in files and sha(files[name][offset:offset + 0x90]) == FX_SHA256:
            return files[name][offset:offset + 0x90]
    for data in files.values():
        for offset in (0x330, 0xB30):
            if len(data) in (2048, 4096) and sha(data[offset:offset + 0x90]) == FX_SHA256:
                return data[offset:offset + 0x90]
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
        pac_files = read_files(pacman)
        prom = find(pac_files, PROM_SHA256, PROM_NAMES)
        if prom is None:
            raise Stop(f"{pacman} has no Pac-Man sound PROM (pm1-3.1m or 82s126.1m). Use puckman.zip, "
                       "or a Pac-Man set that includes its PROMs")
        fx = find_fx(pac_files)
        if fx is None:
            raise Stop(f"{pacman} has no Pac-Man program ROM with the sound effects "
                       "(pm1_prg8.6p or pacman.6j)")
        new = build(u29, prom, fx)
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
