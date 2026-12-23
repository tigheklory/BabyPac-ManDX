#!/usr/bin/env python3
"""Baby Pac-Man DX sound upgrade: make a new sound ROM (U29) from your own ROMs.

    python3 make_sound_rom.py BABYPAC PACMAN [OUTPUT_FOLDER]
    python3 make_sound_rom.py --hybrid MSPACMAN BABYPAC PACMAN [OUTPUT_FOLDER]

BABYPAC  your Baby Pac-Man set 1 (MAME babypac.zip, or a folder of its files). The original
         game or a DX set both work: only the sound ROM U29 is changed.
PACMAN   your Pac-Man ROMs: MAME puckman.zip, a full pacman set, mspacman.zip (it holds the
         Pac-Man files too), or a folder. Two things are
         read: the sound waveform PROM (pm1-3.1m / 82s126.1m) and the sound effect table in
         the last program ROM (pm1_prg8.6p / pacman.6j).
OUTPUT   a new folder (default: BabyPacManDX-Sound, or BabyPacManDX-Sound-Hybrid). It
         receives 891-12-u29.764 to program into a 2764/27C64 EPROM for socket U29, and
         babypac.zip for MAME.
MSPACMAN (--hybrid only) your Ms. Pac-Man ROMs: MAME mspacman.zip or a folder. Its sound
         effect table is read from u7 (decrypted here, as the Ms. Pac-Man board does). Your
         mspacman.zip also has the Pac-Man files, so it can be given as PACMAN too.

Needs only Python 3.8 or newer. Your files are only read. Every input is checked by
SHA-256 before anything is written.

What changes (only the sound program in U29):
- The start tune plays at Pac-Man's pitch and speed, with Pac-Man's bass waveform and fade.
- Pac-Man's sounds, played by a port of Pac-Man's own sound-effect engine: the siren (first
  stage), frightened ghosts, dots, fruit, ghost eaten, Baby's death and the credit sound.
  The dots, fruit and ghost sounds mix into the siren or frightened sound, as in Pac-Man.
- With --hybrid: the same, but the frightened and ghost-eaten sounds are Ms. Pac-Man's.
All other sounds are Baby Pac-Man's own.
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path
import sys
import zipfile

VERSION = "sound-5"
U29 = "891-12-u29.764"
U29_SHA256 = "8cc9631dfd97bae0f83dedc64a2b9d68cbc81e121b97ef1ae42de27545602f2d"
PROM_SHA256 = "8e723ad91e46ef1a186b2ed3c99a8bf1c571786bc7ceae2b367cbfc80857a394"
PROM_NAMES = ("pm1-3.1m", "82s126.1m")
FX_SHA256 = "54df8b9c4ae402dd6f0f8d5b507566c7ad08df218e0f763a12369578b9e15e81"  # $3B30-$3BBF
FX_NAMES = (("pm1_prg8.6p", 0x330), ("pacman.6j", 0xB30))
MS_FX_SHA256 = "c606354dbea88193b35b2599487423f904f657fafa22de7128af615d90f4dc76"  # decrypted u7
MS_FX_NAMES = ("u7", "boot4")
BABYPAC_FILES = ("891-u2.732", "891-u6.732", "891-16-u09.764", "891-11-u10.764",
                 "891-05-u11.764", "891-06-u12.764", U29)

BASE = 0xE000                      # U29 is decoded at $C000 and mirrored at $E000
E_CLOCK = 3579545 / 4
FRAME = round(E_CLOCK / 60.606)    # one Pac-Man frame in 6803 cycles
CENTS = -626.6                     # Baby Pac-Man's tune is 626.6 cents above Pac-Man's
OLD_RATE = E_CLOCK / (72 + 30 / 128)

# Memory. $F600-$FA63 held Baby Pac-Man's tune, dot, siren and effect engines, all replaced.
TUNE_TABLE = 0xF600
FREE1, FREE1_END = 0xF600, 0xFA64  # tune table, records, code
BASS_PAGE, MELODY_PAGE, WAVE_PAGE = 0xFB, 0xFC, 0xFD   # WAVE_PAGE: Pac-Man's 8 waveforms
CODE, CODE_END = 0xFE00, 0xFFEF
VOLUME_TABLE, VOLUME_TABLE_END = 0xE8D7, 0xE900   # 41 free bytes in the original program
BALANCE = 0xFFEF                   # keeps U29's power-on ROM sum

# Tune.
TUNE_SAMPLES = 210
UNIT_EXTRA, ROW_EXTRA = 49, 90     # cycles per unit and per row (measured, sound-build-05)
MELODY_AMP = 63
BASS_RMS_RATIO = 0.92
VSTART, DECAY = 238, 17
RETRIGGER = {48}
ORIGINAL_END = bytes([0x00, 0x0C, 0x00, 0xF7, 0xA8, 0xE9, 0xC0, 0x00, 0x00, 0x00, 0x00, 0x00,
                      0x00, 0xED, 0x64, 0x00, 0x04, 0x00, 0x00, 0x00, 0x00])   # RAM $84-$98
TUNE_PAD = 1

# Pac-Man effects. Records 0-1: voice 1, 2-9: voice 2, 10-15: voice 3 ($3B30-$3BAF).
REC_SIREN, REC_FRIGHT = 2, 7
REC_DOT_A, REC_FRUIT, REC_GHOST, REC_DEATH_1, REC_DEATH_2, REC_CREDIT = 10, 12, 13, 14, 15, 1
MIX = 0x80                         # a voice-3 effect: mixed into the siren or frightened sound
HYBRID_RECORDS = (7, 13)           # Ms. Pac-Man's frightened and ghost-eaten sounds
VOICE1_RECORDS = (0, 1)            # Pac-Man's voice 1 takes its frequency 4 bits lower
TAKEOVER = [(0x01, MIX | REC_DOT_A), (0x02, MIX | REC_DEATH_1), (0x03, MIX | REC_DEATH_2),
            (0x08, MIX | REC_GHOST), (0x09, MIX | REC_FRUIT), (0x17, REC_CREDIT)]
# internal sound number (after Baby Pac-Man's table $E149) -> Pac-Man record:
# $01 dot (raw $12), $02/$03 death (raw $13/$14), $08 ghost eaten (raw $19),
# $09 fruit (raw $1A), $17 credit (raw $00, from the pinball board).
# Even timing. Samples sit on a fixed grid of BG_CYCLES (or SA_CYCLES) cycles. The once-a-frame
# effect update is done in short pieces between samples; each piece waits on the 6803's free-
# running counter until it has used a whole number K of sample periods, and every voice's phase
# is then moved on K steps, so the waveforms stay where they would have been.
BG_CYCLES, SA_CYCLES = 99, 54      # per sample, background (two voices) and stand-alone
BG_SLOTS = (75, 74)                # sample periods per half frame (149 x 99 = 60.67 Hz)
BG_K, SA_K = 3, 5                  # sample periods one piece of the frame update takes
SA_SLOTS = (137, 136)              # stand-alone, in two runs (273 x 54 = 60.71 Hz)
SA_SPLIT = 5                       # cycles between the two stand-alone runs (LDAA #; STAA)
BG_PREPOST, SA_PREPOST = 43, 46    # cycles of a piece outside the counter's window (measured)
FRC = 0x09                         # free-running counter, high byte (low byte latched)
VOLUME_K, BIAS_K = 12, 90          # sample x 16 x volume x 12 / 256 = 0.75 x sample x volume

# RAM. Voice blocks (25 bytes): the 8-byte record, then the engine state.
VB, VA = 0xA0, 0xC0
F = {"cnt": 8, "cur": 9, "flag": 10, "vmode": 11, "vol": 12, "act": 13, "m": 14, "recno": 16,
     "bias": 17, "wpg": 18, "ph": 19, "st": 21, "wb": 23, "vk": 24}
RAM = {"tmp": 0xB9, "cb": 0xBA, "cnt": 0xBB, "fcnt": 0xBC, "t0": 0xBD, "rq": 0xBF, "half": 0xDF,
       "tgt": 0xE0, "n2": 0xE6, "vdirty": 0xE8,        # tgt shares src, n2 shares blk: fx_start's, never live at once
       "sflag": 0xD9, "toggle": 0xDA, "kr": 0xDB, "prio": 0xDD, "srec": 0xDE, "src": 0xE0,
       "dst": 0xE2, "n": 0xE4, "blk": 0xE5, "tmp2": 0xE7}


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
    a.op(0x86, MELODY_PAGE); a.op(0x97, 0x89)                 # melody page: silent area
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
    a.op(0x86, MELODY_PAGE)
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




def voice(a: Asm, v: int):
    """One Pac-Man voice: 32-sample waveform x volume (39 cycles). Leaves the sample in A."""
    a.op(0xDC, v + F["ph"]); a.op(0xD3, v + F["st"])       # LDD ph; ADDD step
    a.op(0x84, 0x1F); a.op(0x9A, v + F["wb"]); a.op(0xDD, v + F["ph"])   # wrap in the waveform
    a.op(0xDE, v + F["wpg"]); a.op(0xA6, 0x00)             # LDX page:index; LDAA 0,X
    a.op(0xD6, v + F["vk"]); a.op(0x3D)                    # x volume (MUL)


def fx_code(a: Asm):
    """A port of Pac-Man's effect engine ($2DEE) for one effect per voice. X = voice block."""
    r = RAM
    a.label("fx_idle")
    a.op(0x6F, F["act"])
    a.label("fx_silent")
    for f in ("vk", "bias", "st"):
        a.op(0x6F, F[f])
    a.op(0x6F, F["st"] + 1); a.op(0x86, WAVE_PAGE); a.op(0xA7, F["wpg"]); a.op(0x39)
    a.label("fx_start")                                    # B = record number
    a.op(0xE7, F["recno"]); a.op(0xDF, r["blk"])
    a.op(0x58); a.op(0x58); a.op(0x58); a.ext(0xCE, "records"); a.op(0x3A); a.op(0xDF, r["src"])
    for i in range(0, 8, 2):                               # the 8-byte record, 2 bytes at a time
        a.op(0xDE, r["src"]); a.op(0xEC, i); a.op(0xDE, r["blk"]); a.op(0xED, i)
    a.op(0xA6, 0x03); a.op(0x84, 0x7F); a.op(0xA7, F["cnt"])         # count = length
    a.op(0xA6, 0x01); a.op(0xA7, F["cur"]); a.op(0x6F, F["flag"])    # current = base
    a.op(0xA6, 0x06); a.op(0x44); a.op(0x44); a.op(0x44); a.op(0x44); a.op(0xA7, F["vmode"])
    a.op(0xE6, 0x06); a.op(0x85, 0x08); a.br(0x27, "fx_v")
    a.op(0x5F)
    a.label("fx_v")
    a.op(0xE7, F["vol"]); a.op(0x86, 0x01); a.op(0xA7, F["act"])
    a.op(0xE6, 0x00); a.op(0x54); a.op(0x54); a.op(0x54); a.op(0x54); a.op(0xC4, 0x07)   # octave
    a.op(0xD7, r["n"]); a.op(0xDC, r["kr"])
    a.label("fx_shift")
    a.ext(0x7D, r["n"]); a.br(0x27, "fx_m")
    a.op(0x05); a.ext(0x7A, r["n"]); a.br(0x20, "fx_shift")   # ASLD
    a.label("fx_m")
    a.op(0xED, F["m"])
    a.op(0xA6, 0x00); a.op(0x84, 0x07); a.op(0x48); a.op(0x48); a.op(0x48); a.op(0x48); a.op(0x48)
    a.op(0xA7, F["wb"]); a.op(0x86, WAVE_PAGE); a.op(0xA7, F["wpg"]); a.ext(0x7E, "fx_vol")
    a.label("fx_frame")
    a.op(0x6D, F["act"]); a.br(0x26, "fx_on"); a.ext(0x7E, "fx_silent")
    a.label("fx_on")
    a.op(0x6A, F["cnt"]); a.br(0x26, "fx_cur")
    a.op(0x6D, 0x05); a.br(0x27, "fx_rep")                 # repeat count 0: endless
    a.op(0x6A, 0x05); a.br(0x26, "fx_rep")
    a.ext(0x7E, "fx_idle")                                 # the effect is over
    a.label("fx_rep")
    a.op(0xA6, 0x03); a.op(0x84, 0x7F); a.op(0xA7, F["cnt"])
    a.op(0x6D, 0x03); a.br(0x2A, "fx_apply")               # no reverse
    a.op(0x60, 0x02)                                       # NEG step
    a.op(0xA6, F["flag"]); a.op(0x85, 0x01); a.br(0x26, "fx_second")
    a.op(0x8A, 0x01); a.op(0xA7, F["flag"]); a.br(0x20, "fx_cur")   # first half: skip
    a.label("fx_second")
    a.op(0x84, 0xFE); a.op(0xA7, F["flag"])
    a.label("fx_apply")
    a.op(0xA6, 0x01); a.op(0xAB, 0x04); a.op(0xA7, 0x01); a.op(0xA7, F["cur"])
    a.op(0xA6, 0x06); a.op(0xAB, 0x07); a.op(0xA7, 0x06)
    a.op(0xE6, F["vmode"]); a.op(0xC5, 0x08); a.br(0x26, "fx_cur")
    a.op(0xA7, F["vol"]); a.ext(0x7C, r["vdirty"])         # the volume changed
    a.label("fx_cur")
    a.op(0xA6, F["cur"]); a.op(0xAB, 0x02); a.op(0xA7, F["cur"])
    a.op(0xE6, F["m"] + 1); a.op(0x3D); a.op(0x97, r["tmp2"])       # cur x M low
    a.op(0xA6, F["cur"]); a.op(0xE6, F["m"]); a.op(0x3D)            # cur x M high
    a.op(0xDB, r["tmp2"]); a.op(0x89, 0x00); a.op(0xED, F["st"])     # step = cur x M / 256
    a.op(0xE6, F["vmode"]); a.br(0x27, "fx_chk"); a.op(0xC1, 0x04); a.br(0x22, "fx_chk")
    a.op(0x5A); a.op(0x86, 0x01)                           # mask = 2^(mode-1) - 1
    a.label("fx_mask")
    a.op(0x5D); a.br(0x27, "fx_mask_done"); a.op(0x48); a.op(0x5A); a.br(0x20, "fx_mask")
    a.label("fx_mask_done")
    a.op(0x4A); a.op(0x94, r["fcnt"]); a.br(0x26, "fx_chk")
    a.op(0xA6, F["vol"]); a.op(0x84, 0x0F); a.br(0x27, "fx_chk"); a.op(0x4A); a.op(0xA7, F["vol"])
    a.br(0x20, "fx_vol")
    a.label("fx_chk")                                      # volume unchanged: nothing to compute
    a.ext(0x7D, r["vdirty"]); a.br(0x26, "fx_dirty"); a.op(0x39)
    a.label("fx_dirty")
    a.ext(0x7F, r["vdirty"])
    a.label("fx_vol")                                      # volume x 12 and its bias, from a table
    a.op(0xE6, F["vol"]); a.op(0xC4, 0x0F); a.op(0x3C); a.ext(0xCE, VOLUME_TABLE); a.op(0x3A)
    a.op(0xA6, 0x00); a.op(0xE6, 0x10); a.op(0x38); a.op(0xA7, F["vk"]); a.op(0xE7, F["bias"]); a.op(0x39)


def tables_code(a: Asm):
    a.label("take_table")
    for number, record in TAKEOVER:
        a.op(number, record)
    a.op(0xFF, 0x00)
    a.label("unused")
    a.op(0x39)


def sa_code(a: Asm):
    r = RAM
    # Stand-alone effect (B = record), a foreground sound like Baby Pac-Man's own.
    a.label("sa_start")
    a.op(0x37); a.ext(0xCC, "kr_sa"); a.op(0xDD, r["kr"]); a.op(0x33)
    a.ext(0xCE, VA); a.ext(0xBD, "fx_start")
    a.ext(0xBD, "sa_frame")
    a.ext(0x7D, VA + F["act"]); a.br(0x27, "sa_end")
    a.op(0x86, SA_SLOTS[0])
    a.label("sa_go")
    a.op(0x97, r["cnt"])
    a.label("sa_loop0")                                    # 54 cycles
    voice(a, VA); a.op(0x9B, r["cb"]); a.op(0x97, 0x02)
    a.ext(0x7A, r["cnt"]); a.br(0x26, "sa_loop0")
    a.op(0x86, SA_SLOTS[1]); a.op(0x97, r["cnt"])
    a.label("sa_loop1")
    voice(a, VA); a.op(0x9B, r["cb"]); a.op(0x97, 0x02)
    a.ext(0x7A, r["cnt"]); a.br(0x26, "sa_loop1")
    a.op(0xDC, FRC); a.op(0xDD, r["t0"])
    a.ext(0x7C, r["fcnt"]); a.ext(0xBD, "sa_frame"); a.ext(0xBD, "sa_pad")
    a.ext(0x7D, VA + F["act"]); a.br(0x27, "sa_end")
    a.op(0x86, SA_SLOTS[0]); a.op(0x90, r["n"]); a.br(0x20, "sa_go")
    a.label("sa_end")
    a.op(0x86, 0x80); a.op(0x97, 0x02); a.op(0x39)
    a.label("sa_frame")
    a.ext(0xCE, VA); a.ext(0xBD, "fx_frame")
    a.op(0x86, 0x80); a.op(0x90, VA + F["bias"]); a.op(0x97, r["cb"]); a.op(0x39)


def pad(a: Asm, name: str, voices: tuple[int, ...], cycles: int, prepost: int, k: int):
    """End of a piece of frame work begun with t0 = counter. Usually the piece fits in k sample
    periods: every voice's phase is moved on k steps, then the piece waits until it has taken
    exactly k periods. A longer piece (a new effect starting) counts its own K first."""
    r = RAM
    target = k * cycles - prepost
    limit = target - (len(voices) * (13 + 5 * k) + 5 + 16 + 4)
    a.label(name)
    a.op(0xDC, FRC); a.op(0x93, r["t0"]); a.op(0x83, *limit.to_bytes(2, "big"))
    a.br(0x24, name + "_long")                             # BCC: it took too long
    for v in voices:
        a.op(0xDC, v + F["ph"])
        for _ in range(k):
            a.op(0xD3, v + F["st"])
        a.op(0x84, 0x1F); a.op(0x9A, v + F["wb"]); a.op(0xDD, v + F["ph"])
    a.op(0x86, k); a.op(0x97, r["n"])
    a.label(name + "_fw")
    a.op(0xDC, FRC); a.op(0x93, r["t0"]); a.op(0x83, *target.to_bytes(2, "big")); a.br(0x25, name + "_fw")
    a.op(0x39)
    per_k = 13 + 15 * len(voices)                          # cycles each K costs below
    fixed = 26 * len(voices) + 24 + 17 + 13 + 10           # cycles after the K count, not per K
    a.label(name + "_long")
    a.op(0xDC, FRC); a.op(0x93, r["t0"]); a.op(0xC3, *(prepost + fixed).to_bytes(2, "big"))
    a.ext(0x7F, r["n"])
    a.label(name + "_k")
    a.ext(0x7C, r["n"]); a.op(0x83, *(cycles - per_k).to_bytes(2, "big")); a.br(0x24, name + "_k")
    for v in voices:
        a.ext(0xCE, v); a.op(0xD6, r["n"]); a.op(0xD7, r["n2"]); a.op(0xEC, F["ph"])
        a.label(f"{name}_{v:X}")
        a.op(0xE3, F["st"]); a.ext(0x7A, r["n2"]); a.br(0x26, f"{name}_{v:X}")
        a.op(0x84, 0x1F); a.op(0xAA, F["wb"]); a.op(0xED, F["ph"])
    a.op(0x96, r["n"]); a.op(0xC6, cycles); a.op(0x3D); a.op(0x83, *prepost.to_bytes(2, "big"))
    a.op(0xDD, r["tgt"])
    a.label(name + "_w")
    a.op(0xDC, FRC); a.op(0x93, r["t0"]); a.op(0x93, r["tgt"]); a.br(0x25, name + "_w")
    a.op(0x39)


def engine_code(a: Asm):
    r = RAM
    # Background: Pac-Man's siren or frightened sound on voice A, voice-3 effects on voice B.
    a.label("bg_siren")
    a.op(0xC6, REC_SIREN); a.br(0x20, "bg_start")
    a.label("bg_fright")
    a.op(0xC6, REC_FRIGHT)
    a.label("bg_start")
    # A background sound never returns: the stack is started afresh (also done at "idle").
    a.op(0x8E, 0x00, 0xFF)                                 # LDS #$00FF
    a.op(0x37)                                             # PSHB
    a.ext(0xCC, "kr_bg"); a.op(0xDD, r["kr"])
    a.ext(0xCE, VB); a.ext(0xBD, "fx_idle")
    a.op(0x33); a.ext(0xCE, VA); a.ext(0xBD, "fx_start")   # PULB
    a.ext(0x7F, r["rq"]); a.op(0x86, 0x01); a.op(0x97, r["sflag"])
    a.ext(0xBD, "bg_work1"); a.ext(0xBD, "bg_work2")       # the first frame, before any sample
    a.op(0x86, 0xFF); a.op(0x97, r["half"]); a.op(0x86, BG_SLOTS[1])
    a.label("bg_seg")
    a.op(0x97, r["cnt"])
    a.label("bg_loop")                                     # 99 cycles
    voice(a, VA); a.op(0x97, r["tmp"])
    voice(a, VB); a.op(0x9B, r["tmp"]); a.op(0x9B, r["cb"]); a.op(0x97, 0x02)
    a.ext(0x7A, r["cnt"]); a.br(0x26, "bg_loop")
    a.op(0xDC, FRC); a.op(0xDD, r["t0"])                   # a piece of the frame update
    a.ext(0x73, r["half"]); a.br(0x2B, "bg_second")
    a.ext(0xBD, "bg_work1"); a.ext(0xBD, "bg_pad")
    a.op(0x86, BG_SLOTS[0]); a.op(0x90, r["n"]); a.br(0x20, "bg_seg")
    a.label("bg_second")
    a.ext(0xBD, "bg_work2"); a.ext(0xBD, "bg_pad")
    a.op(0x86, BG_SLOTS[1]); a.op(0x90, r["n"]); a.br(0x20, "bg_seg")
    a.label("bg_work1")                                    # frame count, request, voice A
    a.ext(0x7C, r["fcnt"])
    a.op(0xD6, r["rq"]); a.br(0x27, "bg_a")
    a.ext(0x7F, r["rq"]); a.op(0x5A)
    a.ext(0x7D, VB + F["act"]); a.br(0x27, "bg_accept")
    a.op(0xF1, (VB + F["recno"]) >> 8, (VB + F["recno"]) & 0xFF); a.br(0x25, "bg_a")   # lower: drop
    a.label("bg_accept")
    a.ext(0xCE, VB); a.ext(0xBD, "fx_start")
    a.label("bg_a")
    a.ext(0xCE, VA); a.ext(0xBD, "fx_frame"); a.br(0x20, "bg_cb")
    a.label("bg_work2")                                    # voice B
    a.ext(0xCE, VB); a.ext(0xBD, "fx_frame")
    a.label("bg_cb")
    a.op(0x86, 0x80); a.op(0x90, VA + F["bias"]); a.op(0x90, VB + F["bias"]); a.op(0x97, r["cb"])
    a.op(0x39)
    # Takeover (replaces LDS #$00FF at $E1AC; A = internal sound number, B = priority).
    a.label("take")
    a.op(0xD7, r["prio"]); a.ext(0xCE, "take_table")
    a.label("take_find")
    a.op(0xE6, 0x00); a.op(0xC1, 0xFF); a.br(0x27, "take_orig")
    a.op(0x11); a.br(0x27, "take_found")                   # CBA
    a.op(0x08); a.op(0x08); a.br(0x20, "take_find")
    a.label("take_found")
    a.op(0xE6, 0x01)
    a.op(0x81, 0x01); a.br(0x26, "take_kind")              # the dot: alternate the two halves
    a.ext(0x73, r["toggle"]); a.br(0x2B, "take_kind"); a.op(0x5C)
    a.label("take_kind")
    a.op(0x5D); a.br(0x2A, "take_sa")
    a.op(0xC4, 0x7F); a.ext(0x7D, r["sflag"]); a.br(0x27, "take_sa")
    a.op(0x5C); a.op(0xD7, r["rq"]); a.op(0x3B)            # request it; RTI into the siren
    a.label("take_sa")
    a.op(0xC4, 0x7F); a.op(0xD7, r["srec"]); a.ext(0x7F, r["sflag"])
    a.op(0x8E, 0x00, 0xFF); a.op(0xD6, r["prio"]); a.op(0xD7, 0x80); a.op(0x0E)
    a.op(0xD6, r["srec"]); a.ext(0xBD, "sa_start"); a.ext(0x7E, 0xE1C0)
    a.label("take_orig")
    a.op(0xD6, r["prio"]); a.ext(0x7F, r["sflag"]); a.op(0x8E, 0x00, 0xFF); a.ext(0x7E, 0xE1AF)
    # Background dispatch (replaces LDA $81; BEQ * at $E1D1): every way to the idle loop or to a
    # background sound passes here, so the mixing flag is cleared; the new background sets it.
    # From here the program never returns or resumes (resuming is $E1C0's RTI, just before),
    # so whatever is still on the stack is dead: start it afresh. Priority-3 commands (siren,
    # frightened, bg1, stop) keep the interrupted sound's frame for that resume; without this,
    # each one that went on to a background or to idle left its frame behind for good.
    a.label("idle")
    a.op(0x8E, 0x00, 0xFF)                                 # LDS #$00FF
    a.ext(0x7F, r["sflag"]); a.op(0x96, 0x81); a.br(0x27, "idle_wait"); a.ext(0x7E, 0xE207)
    a.label("idle_wait")
    a.br(0x20, "idle_wait")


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

def decrypt_u7(data: bytes) -> bytes:
    """Ms. Pac-Man's u7 as the CPU reads it at $3000 (address and data lines are swapped;
    this permutation reproduces the decrypted bytes MAME shows for mspacman)."""
    def swap(value: int, bits: tuple[int, ...]) -> int:
        return sum(((value >> b) & 1) << (len(bits) - 1 - k) for k, b in enumerate(bits))
    return bytes(swap(data[swap(i, (11, 3, 7, 9, 10, 8, 6, 5, 4, 2, 1, 0))], (0, 4, 5, 7, 6, 3, 2, 1))
                 for i in range(0x1000))


def effect_records(fx: bytes, ms_fx: bytes | None = None) -> bytes:
    """The 16 records the engine plays: Pac-Man's, with Ms. Pac-Man's for --hybrid."""
    records = bytearray(fx[:128])
    if ms_fx is not None:
        for n in HYBRID_RECORDS:
            records[8 * n:8 * n + 8] = ms_fx[8 * n:8 * n + 8]
    for n in VOICE1_RECORDS:
        # Pac-Man writes voice 1's 16-bit frequency into nibbles 0-3 of its 20-bit register
        # ($2D13/$2EE8, copied by $009D), voices 2 and 3 into nibbles 1-4: one octave value
        # here is the same pitch as that octave minus 4 on voices 2 and 3.
        octave = (records[8 * n] >> 4) & 7
        if octave < 4:
            raise Stop("internal error: voice 1 octave")
        records[8 * n] = (records[8 * n] & 0x8F) | ((octave - 4) << 4)
    return bytes(records)


def build(u29: bytes, prom: bytes, fx: bytes, ms_fx: bytes | None = None) -> bytes:
    if sha(u29) != U29_SHA256:
        raise Stop("U29 (891-12-u29.764) is not the original Baby Pac-Man set 1 sound ROM")
    if sha(prom) != PROM_SHA256:
        raise Stop("the Pac-Man sound PROM does not match")
    if sha(fx) != FX_SHA256:
        raise Stop("the Pac-Man sound effect table does not match")
    if ms_fx is not None and sha(ms_fx) != MS_FX_SHA256:
        raise Stop("the Ms. Pac-Man sound effect table does not match")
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
    waves = bytes((prom[i] & 0x0F) * 16 for i in range(256))          # 8 waveforms x 32
    pages = {BASS_PAGE: bytes(128 + x for x in bass), MELODY_PAGE: melody, WAVE_PAGE: waves}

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

    # Rate constants: step = (current x (k << octave)) / 256, k = 256 x 12000 / sample rate.
    k = lambda cycles: round(256 * 12000 * cycles / E_CLOCK)      # per-sample cycles
    a = Asm()
    a.org(FREE1 + len(table))
    a.label("records")
    a.op(*effect_records(fx, ms_fx))
    a.labels["kr_bg"] = k(BG_CYCLES)
    a.labels["kr_sa"] = k(SA_CYCLES + SA_SPLIT / sum(SA_SLOTS))
    fx_code(a)
    engine_code(a)
    pad(a, "sa_pad", (VA,), SA_CYCLES, SA_PREPOST, SA_K)
    a.org(VOLUME_TABLE)
    a.op(*[v * VOLUME_K for v in range(16)]); a.op(*[v * BIAS_K >> 4 for v in range(16)])
    a.org(CODE)
    tune_code(a)
    sa_code(a)
    pad(a, "bg_pad", (VA, VB), BG_CYCLES, BG_PREPOST, BG_K)
    tables_code(a)
    blocks = a.resolve()
    limits = {FREE1 + len(table): FREE1_END, CODE: CODE_END, VOLUME_TABLE: VOLUME_TABLE_END}
    for origin, data in blocks:
        if origin + len(data) > limits[origin]:
            raise Stop(f"internal error: block at ${origin:04X} does not fit ({len(data)} bytes)")
    for address, data in [(p << 8, d) for p, d in pages.items()] + [b for b in blocks if b[0] != FREE1 + len(table)]:
        if any(x != 0xFF for x in rom[at(address):at(address) + len(data)]):
            raise Stop(f"internal error: ${address:04X} is not free")
    rom[at(FREE1):at(FREE1_END)] = b"\xFF" * (FREE1_END - FREE1)   # the replaced engines
    rom[at(TUNE_TABLE):at(TUNE_TABLE) + len(table)] = table
    for address, data in [(p << 8, d) for p, d in pages.items()] + blocks:
        rom[at(address):at(address) + len(data)] = data
    # Hooks: the dispatcher's takeover, the two background jumps, and the command table.
    patches = {0xE1AC: (b"\x8e\x00\xff", bytes([0x7E]) + a.labels["take"].to_bytes(2, "big")),
               0xE213: (b"\x7e\xf8\x7c", bytes([0x7E]) + a.labels["bg_siren"].to_bytes(2, "big")),
               0xE219: (b"\x7e\xf8\x92", bytes([0x7E]) + a.labels["bg_fright"].to_bytes(2, "big")),
               0xE1D1: (b"\x96\x81\x27", bytes([0x7E]) + a.labels["idle"].to_bytes(2, "big"))}
    table_entries = {0: a.labels["tune"], 1: a.labels["unused"], 2: a.labels["unused"],
                     3: a.labels["unused"], 8: a.labels["unused"], 9: a.labels["unused"]}
    originals = {0: 0xF9C4, 1: 0xF7AA, 2: 0xF8A8, 3: 0xF8BE, 8: 0xF8D4, 9: 0xF8EA}
    for entry, target in table_entries.items():
        address = 0xE010 + 2 * entry
        patches[address] = (originals[entry].to_bytes(2, "big"), target.to_bytes(2, "big"))
    for address, (old, new) in patches.items():
        if bytes(u29[at(address):at(address) + len(old)]) != old:
            raise Stop(f"internal error: unexpected bytes at ${address:04X}")
        rom[at(address):at(address) + len(new)] = new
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


def find_ms_fx(files: dict[str, bytes]) -> bytes | None:
    named = [files[n] for n in MS_FX_NAMES if n in files]
    for data in named + [d for d in files.values() if len(d) == 4096]:
        if len(data) != 4096:
            continue
        for table in (decrypt_u7(data)[0xB30:0xBC0], data[0xB30:0xBC0]):   # u7, or unencrypted
            if sha(table) == MS_FX_SHA256:
                return table
    return None


def main(argv: list[str]) -> int:
    argv = list(argv)
    mspacman = None
    if len(argv) > 2 and argv[1] == "--hybrid":
        mspacman = Path(argv[2])
        del argv[1:3]
    if len(argv) < 3 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0 if len(argv) > 1 else 1
    babypac, pacman = Path(argv[1]), Path(argv[2])
    default = "BabyPacManDX-Sound-Hybrid" if mspacman else "BabyPacManDX-Sound"
    output = Path(argv[3]) if len(argv) > 3 else Path(default)
    try:
        for path in (babypac, pacman) + ((mspacman,) if mspacman else ()):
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
        ms_fx = None
        if mspacman:
            ms_fx = find_ms_fx(read_files(mspacman))
            if ms_fx is None:
                raise Stop(f"{mspacman} has no Ms. Pac-Man u7 ROM with the sound effects")
        new = build(u29, prom, fx, ms_fx)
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
