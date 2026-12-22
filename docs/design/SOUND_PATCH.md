# Sound patch: tune, bass, and a siren that keeps playing (U29 only)

Requests (Tighe, 2026-12-22, no prompt ID):
- In Pac-Man the siren keeps playing while Pac-Man eats dots; in Baby Pac-Man each dot cuts it.
  Fix that.
- Build the sound patch from both games' ROMs, "an easy python script for people".
- The tune-at-the-maze timing (DX menu) and the mode select screen are for later.

Background: `docs/design/START_TUNE_COMPARISON.md` (the tune, sound-builds 01-08).

## What the user runs

`tools/sound/make_sound_rom.py` needs only Python 3.8 or newer:

```sh
python3 make_sound_rom.py babypac.zip puckman.zip
```

It takes three arguments:
- **BABYPAC:** the user's Baby Pac-Man set 1, original or DX. Only the original U29 is read.
- **PACMAN:** a Pac-Man set, read only for its sound waveform PROM: `pm1-3.1m` in `puckman`,
  `82s126.1m` in a full `pacman` set. Both are recognised by SHA-256
  `8e723ad9…a394` (CRC32 `a9cc86bf`).
- **OUTPUT:** a new folder. It gets `891-12-u29.764` and, if all seven Baby Pac-Man files were
  given, `babypac.zip` for MAME.

Wrong or missing inputs stop it before anything is written. No Pac-Man data is in the repository
or the script.

Developer builds use `tools/sound/build_sound.py`. It writes a numbered folder with MAME sets
for the original game and for DX 1.0.

## Design

These are disassembly conclusions from U29; the cycle counts follow the MC6801 timing.

**The tune.** As sound-build-07, with these changes:
- the bass waveform is Pac-Man's own, waveform 2 of the user's PROM, repeated 8 times per
  sample over the 256-entry page;
- the melody is a signed sine of amplitude 63, the original melody's level;
- melody rests point to a silent area and reset the phase;
- the table is 6 bytes per row.

**Why the siren stopped.** In the original:
- The dot sound (raw `$12`, internal 1, `$F7AA`) is a foreground sound. The dispatcher accepts
  it at `$E1AC`, resets the stack, and plays a stored 70-sample table at varying rates. Then it
  writes the DAC to `$80` and waits 45 ms.
- After that, the background starts again: the siren restarts from its row at `$F87C`/`$F892`.
- The dot routine also uses the siren's RAM (`$8A`, `$8C`).

**The new siren engine.** The two sirens (raw `$15` → `$F87C`, raw `$16` → `$F892`) now jump to
a new engine:
- **Same rows and loader.** It uses the original row loader `$F90D` and next-row code `$F900`,
  and the same carrier and sweep pages.
- **Same loop length.** The loop is still **108 cycles**, so pitch, sweep and row timing are
  unchanged. The time comes from the third oscillator: both siren rows set it to zero (page
  `$F1`, all zero; step `$0000`), so dropping it changes nothing.
- **Each sample:**
  - siren sample × gain / 256 + bias (`MUL`);
  - plus a signed dot sample from page `$FD`, which is 0 when no dot plays;
  - written to the DAC.
- **Dot command.** At `$E1AC`, if the command is the dot (internal 1) and the new siren is
  running (flag `$BB`), the code doesn't take over. It starts the dot voice and returns (`RTI`)
  into the siren. Any other command clears the flag and takes over as before.
- **The dot voice.** Baby Pac-Man's own 70 samples, played twice per segment. The segment rates
  are the original loop's: 21 + 7n cycles per sample, n = 9…1 or 1…9, and 22 for the fast pass.
  - The two versions alternate strictly, wa-ka. In the original they mostly alternate, because
    the choice follows the sign of the siren's phase byte.
  - A segment ends when the 16-bit phase carries. A new dot sets the step to `$FFFF`, so its
    first segment loads within two samples even if the interrupt lands mid-update.
- **Levels:**

  | | Original | New |
  |---|---|---|
  | Siren peak | ±91 / ±106 | ±42 / ±49 (one gain, so the two sirens keep their balance) |
  | Dot peak | ±127, playing alone | ±76 |

  Pac-Man's dot is 2.1 times its siren, by RMS; this mix gives about 1.8. The constants are
  `DOT_AMP` and `SIREN_AMP`.

**RAM:** `$B0-$BB`; zero at power-on, after U29's RAM test.

**Memory:**
- pages `$FB` (bass), `$FC` (melody), `$FD` (dot);
- code and dot tables at `$FE00`;
- hooks at `$E1AC`, `$F87F`, `$F895`, `$F9C4`;
- tune table at `$F600`;
- ROM-test balance byte at `$FFEF`.

## Builds

- **`sound-build-09_2026-12-22_1518`, superseded.** The dot check sat on every incoming command
  (`$FA8A`), adding 8 cycles to each. Sounds stayed the same but started about 9 µs later.
- **`sound-build-10_2026-12-22_1520`.** The check moved to the takeover point. Rejected commands
  no longer pay anything; takeovers pay 14 cycles, 16 µs.

## Validation of sound-build-10 (MAME 0.276, runtime observations)

Test: DX 1.0, 334 s of automatic play, compared with DX 1.0 and the original U29.

- **The game:** all 1,003 sound commands from the video board are identical.
- **Other sounds:**
  - 354 foreground sounds have identical samples, within 4 samples of start shift;
  - the 22 that differ are the tune and the three sounds that use the siren's engine (raw
    `$13`, `$14`, `$19`). They start from the waveform position the siren leaves.
  - Their spectra compare with the original's at 0.72-0.97. The original's own `$19` sounds
    compare with each other at 0.74-0.94, median 0.79. The difference is within the variation
    the original game already has.
- **The siren:**
  - before the first dot, it equals the original siren × 118/256 + 86, exactly, sample for
    sample;
  - during dots, DAC writes keep the 108-cycle rhythm: 13,654 of 13,883 intervals over 2 s;
    the rest are the 128-sample step and dot starts;
  - the original, over the same span, goes silent for up to 45.9 ms each time.
- **The dot:** it sweeps over the same range as the original's, about 300 Hz to 1 kHz, rising
  or falling.
- **The tune:** the first notes measure 538-539 Hz, as Pac-Man.
- **The script:**
  - it gives the same U29 from the original set and from a DX set;
  - it stops with a message for a Pac-Man set without its PROMs, an existing output folder, and
    a missing file.
- Unit tests OK.

Listening clips (local, `artifacts/sound/`):
- `mame_siren_dots_1_pacman.wav`;
- `mame_siren_dots_2_babypac_original.wav`;
- `mame_siren_dots_3_sound_build_10.wav`;
- `mame_tune_sound_build_10.wav`.

Not tested: Tighe's listening, and the cabinet. Not done yet: a release zip for the sound patch.

## Pac-Man's siren, frightened and dot sounds: `sound-build-14_2026-12-22_1542`

**Request (Tighe, 2026-12-22):**
- He wants to bring over almost all of Pac-Man's sounds where possible: the scared ghosts, the
  dots, the fruit, the credit, and the siren that rises as dots are eaten.
- This build covers the scared-ghost and dot sounds, plus Pac-Man's siren at its first stage
  only. He chose that over keeping Baby Pac-Man's siren under Pac-Man's dot.

**Pac-Man's effect engine.** Disassembly conclusions from the `puckman` program ROM; checked
against the frame-by-frame register trace:
- `$2D0C` runs three voices once per frame, at 60.606 Hz, from 8-byte effect records.
  Voice 1 is at `$3B30`, voice 2 at `$3B40`, voice 3 at `$3B80`.
- Each record holds:
  - the waveform (low 3 bits) and octave (bits 4-6);
  - the start frequency, the step per frame, and the length (bit 7: reverse every repeat);
  - the step per repeat and the repeat count (0 = endless);
  - the volume (high nibble: envelope mode) and the volume per repeat.
- The voice frequency is (current << octave) × 96000 / 65536 Hz.
- A Python model of `$2DEE` (`pacman_effect`) reproduces the trace. Rounded, it gives the
  first siren 422, 469 … 891 Hz, the dot halves 164 … 445 and 492 … 210, and the loops.

**The Pac-Man effects:**

| Voice | Effect | Sound |
|---|---|---|
| 2 | 0-4 | the five siren stages |
| 2 | 5 | frightened |
| 2 | 6 | probably the eyes returning |
| 3 | 0, 1 | the dot (two halves) |
| 3 | 2-5 | fruit, ghost eaten, death and others (identified by their shape, not yet confirmed) |
| 1 | 0, 1 | extra life and credit |

**The script.** It now also reads the 144-byte effect table (`$3B30-$3BBF`, SHA-256
`54df8b9c…5e81`), from `pm1_prg8.6p` (offset `$330`) or `pacman.6j` (offset `$B30`). Both sets
hold the same bytes. Nothing from Namco is stored in the repository.

**U29 changes.** Baby Pac-Man's siren (raw `$15`) and frightened sound (raw `$16`) are replaced
by one two-voice engine. Its parts:
- **The voices.**
  - Voice A plays Pac-Man's siren (voice 2 effect 0, waveform 6, volume 6) or frightened sound
    (effect 5, waveform 4, volume 10).
  - Voice B plays Pac-Man's dot: the two halves alternate, waveform 2, volume 12.
  - The levels are Pac-Man's: (sample − 7.5) × volume × 0.75, so nothing clips.
- **The steps.** Each frequency step comes from the effect model, at the engine's rate. The rate
  is 11,225 samples/s, measured in MAME; the model gives 78 cycles per sample, and 2,551 cycles
  per 32-sample block including the frame tick.
- **The loop.** Each background sound has an intro (Pac-Man's first pass, 23 frames for the
  siren) and a steady loop of 24 frames (siren) or 8 frames (frightened).
- **The frame tick.** A cycle counter steps the effects once per 14,766 cycles, a Pac-Man
  frame, checked every 32 samples.
- **The dot command.** It is handled at `$E1AC` as before. It only sets a request, which the
  next frame tick picks up, as Pac-Man starts effects at its next frame.
- **What goes.** Baby Pac-Man's own siren engine is no longer used, and neither are its dot
  samples (still in the ROM).

**Superseded builds:**
- **sound-build-11:** the rate estimate was 0.4 % off.
- **sound-build-12:** 128-sample blocks made frames last 11 or 23 ms.
- **sound-build-13:** the block estimate was 7 cycles off.

**Validation of sound-build-14** (MAME 0.276, DX 1.0, 334 s of automatic play; runtime
observations):
- **The game:** all 1,003 sound commands from the video board are identical.
- **Other sounds:**
  - 354 foreground sounds have identical samples;
  - the differing ones are the tune and raw `$13`, `$14`, `$19`, which start from leftover
    waveform positions;
  - those compare with the original at 0.68-0.98, median 0.76; the original against itself
    gives 0.74-0.94, median 0.79.
- **The siren:** the pitch sequence matches Pac-Man's trace frame for frame. 423, 470 … 893
  … 329 was read through an approximate conversion; with the measured rate it is Pac-Man's
  value.
- **Timing:** frame ticks average 16.454 ms; Pac-Man's are 16.500 ms.
- **The frightened sound:** 35 → 246 Hz, then the steady 35 → 281 loop, as the model.
- **The script:** the same U29 comes from `puckman.zip`, and from a folder with the Midway
  `pacman.6j` plus the PROM. `pacman.zip` alone (no PROM) is refused with a message.
- Unit tests OK, including the effect model against the trace values.

Clips (local, `artifacts/sound/`):
- `mame_sb14_siren_dots.wav`;
- `mame_sb14_frightened.wav`;
- `mame_original_frightened.wav`.

Not tested: Tighe's listening, and the cabinet.

**Next, proposals:**
- **Siren stages 2-5.** U29 alone can't know when to switch, because the video board sends one
  siren command. Two ways: count the dot commands in U29, if a reliable new-maze event can be
  found in the commands; or a DX change that sends a stage. The second works in DX only.
- **Fruit, credit, ghost-eaten and the other sounds.** These need the commands mapped to Baby
  Pac-Man's sounds, and volume envelopes in the engine.

## Pac-Man's effect engine in U29: `sound-build-17_2026-12-22_1621`

**Request (Tighe, 2026-12-22):** "Let's do the fruit, credit, ghost eaten, baby dying, etc
effects." He also asked about Ms. Pac-Man's sounds, for later.

**Which command is which sound.** Disassembly conclusions:
- **Video board.** It requests sounds through `$84FB`:
  - fruit eaten: `$1A`, at `$81D3`;
  - ghost eaten: `$19`, once in each ghost's code (`$AE13`, `$B1F1`, `$B5D9`, `$BA5A`);
  - Baby's death: `$13` (`$9078`, after the death clears), then `$14` (`$9091`);
  - stop: `$18`;
  - siren and frightened: `$15`, `$16`.
- **Pinball board.** It sends sound commands `$A0-$BF`, forwarded as raw `$00-$1F`. The credit
  is raw `$00`, runtime observation (MAME, at Coin).
- **Pac-Man.** The request bits are set at:
  - `$02F7`: voice 1, effect 1, with the credit count;
  - `$2B3C`: voice 1, effect 0, with a life added;
  - `$1A06`: voice 3, effects 0/1, the dot;
  - `$19C8`: voice 3, effect 2, taken to be the fruit;
  - `$1783`: voice 3, effect 3, after the ghost score;
  - `$12F9` and `$1346`: voice 3, effects 4 and 5, the death sequence.

**Design.** The script stores all 16 Pac-Man effect records, 128 bytes from the owner's ROM,
and a port of Pac-Man's effect engine (`$2DEE`) in 6803 code. Parts:
- **One effect per voice, per frame:**
  - length, step and repeat;
  - reverse, with the base step every other repeat;
  - the volume per repeat;
  - volume envelope modes 1-4, on a frame counter;
  - frequency = (current << octave) × 96000 / 65536.
- **The step** is current × (k << octave) / 256, where k = 256 × 12000 / sample rate. The
  waveform index is the low 5 bits of the phase's high byte; the 8 waveforms are stored as
  sample × 16 at `$FD00`.
- **Volume:** sample × 16 × (12 × volume) / 256, using MUL. That is 0.75 × sample × volume.
  The bias 0.75 × 7.5 × volume is removed per frame, so volume changes don't click.
- **Background** (siren, frightened):
  - voice A holds the background effect, voice B the voice-3 effects;
  - 99 cycles per sample, a frame tick every 32 samples.
  - A new voice-3 request is dropped if a higher-numbered voice-3 effect is still playing, as in
    Pac-Man, where the highest request bit plays.
- **Stand-alone:** one voice, 54 cycles per sample. It is used for the credit, and for voice-3
  effects when no background is playing (the death).
- **Takeover** (`$E1AC`). A table maps Baby Pac-Man's internal sound numbers to Pac-Man records:
  - `$01` → dot, the halves alternating;
  - `$02`/`$03` → death 1/2;
  - `$08` → ghost eaten;
  - `$09` → fruit;
  - `$17` → credit.
  Voice-3 effects mix into a running background and return with `RTI`. Everything else plays
  stand-alone, with the original stack and priority handling.
- **Memory.** Baby Pac-Man's replaced tune, dot, siren and effect engines (`$F600-$FA63`) are
  freed. Their command-table entries and background jumps (`$E010-$E023`, `$E213`, `$E219`) are
  redirected. Raw `$2B` and `$3F` also index entries `$03`/`$09` through table bytes past
  `$1F`; they reach the same handlers, as in the original. Not seen in play.

**Two fixes found while testing**, both runtime observations, traced:
1. **The stack** (sound-build-15 → 16):
   - Priority-3 commands (`$15`-`$18`, `$1B`) run nested in the interrupt and never return, and
     Baby Pac-Man's original sounds all reset the stack when they take over.
   - Mixed effects return with `RTI` instead, so with only priority-3 commands and mixed effects,
     the stack grew into the voice blocks at `$A0-$E7`.
   - After about 90 s of play, the sound CPU stopped taking commands.
   - Fix: a background sound resets the stack (`LDS #$00FF`) when it starts; it never returns.
   - **The same growth existed in sound-builds 10-14**, more slowly, because mixed dots also
     return with `RTI`. It did not show in their 334 s tests, but a long game could have
     corrupted their state. They are superseded.
2. **The death sound** (sound-build-16 → 17). `$18` (stop) clears the background without
   passing the takeover hook, so the "mixing" flag stayed set, and the death was queued for a
   background that no longer ran: silence. Fix: `$E1D1`, the only way to the idle loop or a
   background, now clears the flag. The new background sets it again.

**Validation of sound-build-17** (MAME 0.276, DX 1.0; 334 s of automatic play, and 334 s with
the player going for the fruit; runtime observations):
- **The game:** all sound commands from the video board are identical (1,003).
- **Baby Pac-Man's own sounds:** every one still played by its own code compares identical to
  the original, sample for sample within 5 samples of start shift. The DAC writes were
  separated by program counter. The only difference is the credit, which is now Pac-Man's.
  - Sound starts are about 190 µs later than before, for the takeover table search.
- **The RAM check:** scrambling `$84-$EF` in the original game, while any of the replaced sounds
  played, changed no other sound. That RAM is free for the new engines while they run.
- **Every Pac-Man effect, frame by frame, against the model of Pac-Man's engine** (frequency
  and volume):

  | Effect | Runs | Result |
  |---|---|---|
  | Dot (both halves) | 336 + 229 | exact; 22 cut short by the next request |
  | Ghost eaten | 28 | exact |
  | Fruit | 3 | exact |
  | Credit | 14 | exact |
  | Death 2 | 5 | exact |
  | Death 1 | 6 | exact, but cut short every time |
  | Siren and frightened | — | exact; each restart restarts the effect |

  Death 1 is cut short because Baby Pac-Man sends `$14` 2.05 s after `$13`, while Pac-Man's
  first death part lasts 2.76 s (167 frames).
- Unit tests OK, including the hash of sound-build-17 and the effect model against the Pac-Man
  trace.

Clips (local, `artifacts/sound/`): `mame_credit_*`, `mame_fruit_*`, `mame_ghost_eaten_*` and
`mame_death_*`, each `_original` and `_sound_build_17`.

**Open for Tighe:**
- **The death timing.** Let `$14` cut Pac-Man's first death part, as now, or wait until it
  finishes? Waiting would put the pops about 0.7 s later against Baby's animation.
- **Extra life.** Pac-Man's voice 1 effect 0 is not used: Baby Pac-Man's extra-life sound has
  not been identified.
- **The eyes sound.** Pac-Man's voice 2 effect 6, the eyes returning, is not used.
- **The siren stages.**
- **Ms. Pac-Man's sounds.**

Not tested: Tighe's listening, and the cabinet.
