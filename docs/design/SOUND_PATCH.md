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

The hybrid variant (from sound-build-21) adds the user's Ms. Pac-Man set:

```sh
python3 make_sound_rom.py --hybrid mspacman.zip babypac.zip puckman.zip
```

- **MSPACMAN:** read only for Ms. Pac-Man's sound effect table, in `u7`, which the script
  decrypts as the Ms. Pac-Man board does. MAME's `mspacman.zip` also holds the Pac-Man PROM and
  `pacman.6j`, so it can be given as PACMAN too.

Wrong or missing inputs stop it before anything is written. No Pac-Man or Ms. Pac-Man data is in
the repository or the script.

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

## Credit fix, stack fix and the hybrid: `sound-build-20_2026-12-22_1738` and `sound-build-21_2026-12-22_1738`

**Request (Tighe, 2026-12-22):** the credit sound "is messed up"; keep the pure Pac-Man sounds,
and make a variant with "the siren is pac-man, the eaten dots are ms pac-man the frightened ghost
sound is pac-man but the eaten ghost sound is ms pac-man". Address the sound CPU issue if the
bug can be found. He did not hear the sound stop himself.

**Two variants, one script** (`VERSION` "sound-4"):
- **sound-build-20, Pac-Man:** as sound-build-17, with the two fixes below.
- **sound-build-21, hybrid:** the same, but records 10 and 11 (the dot, both halves) and 13
  (ghost eaten) come from Ms. Pac-Man. Fruit, death and credit were not named in the request
  and stay Pac-Man's.

**1. The credit was 4 octaves too high.** Disassembly conclusion, then a runtime observation:
- Pac-Man's engine writes each voice's 16-bit frequency through `IY` into nibbles 0-3 of the
  frequency registers (`$2EE8-$2EFB`). For voice 1, `IY` = `$4E8C`, which `$009D` copies to
  `$5050`, the lowest nibble of voice 1's 20-bit register. For voices 2 and 3, `IY` = `$4E92`
  and `$4E97`, copied to `$5056` and `$505B`, nibbles 1-4 (their nibble 0 does not exist).
- So voice 1 plays 16 times lower than the same record would on voices 2 and 3:
  (current << octave) × 96000 / 2^20. My port had used the voice-2/3 formula for every voice.
- The MAME register trace of Pac-Man's credit (`puckman`, voice 1, one value per frame):
  316.4, 257.8, 199.2, 140.6, 82.0, 23.4, 82.0, … 433.6 Hz, 13 frames. That equals the model
  divided by 16.
- Sound-build-17 played it at about 5-6 kHz, where the 16 kHz sample rate of the stand-alone
  engine aliases it badly. Its frame-by-frame check had passed because it compared current and
  volume with my model, which had the same error; it did not compare with Pac-Man's own output.
- **Fix:** the script lowers the octave of voice-1 records 0 and 1 by 4 when it stores them
  (credit: 7 → 3). Sound-build-20's credit, logged from the sound CPU, runs 314.9, 257.1,
  197.3 … 432.5 Hz, within 0.5% of Pac-Man's.
- At power-on, Baby Pac-Man sends the credit command five times (3.4-5.8 s); one coin gives
  one credit command and one credit sound. Runtime observations.

**2. The stack, completely.** Disassembly conclusions, checked at runtime:
- `$E1C0` is Baby Pac-Man's resume: when a sound of priority 2 or more ends and the stack is
  not empty, it returns with `RTI` into the sound it interrupted. Priority-3 commands (`$15`-
  `$18`, `$1B`) therefore keep the interrupted sound's frame on the stack, on purpose.
- When a priority-3 command instead goes on to a background or to the idle loop (`$E1D1`), that
  frame is never used again. Sound-build-17 reset the stack only when the siren or frightened
  sound started, so the other paths (bg1, stop, `$1B`) still left frames behind.
- Sound-build-18 tried resetting the stack on the priority-3 path itself. That broke the resume:
  in the comparison, 6 of Baby Pac-Man's own sounds after `$1B` and `$17` were cut short or
  changed, and 5 more started 22-59 samples later. **18 and 19 are superseded.**
- **Fix (20, 21):** the `$E1D1` hook resets the stack (`LDS #$00FF`). From there the program
  never returns or resumes, so nothing on the stack is live. The priority-3 path is original.
- Stack low point, sampled once per frame through 550 s of automatic play:

  | Build | Original video | DX 1.0 |
  |---|---|---|
  | sound-build-17 | `$E5` (into the engine's scratch bytes `$E5-$E7`) | `$EC` |
  | sound-build-20 and 21 | `$F1`, back to `$FF` | `$F6`, back to `$FF` |

**3. Ms. Pac-Man's records.** Disassembly conclusions and runtime observations:
- MAME's decrypted `mspacman` program (read from the `maincpu` region) has the effect table at
  `$3B30` as Pac-Man does, from `u7`. 12 of its 16 records differ from Pac-Man's. Her effect
  engine (`$2D0C`, `$2DEE`) is byte-identical to Pac-Man's; her patches in that area
  (`$2CC1-$2D64`) are in the music player.
- Her voice-3 request sites include Pac-Man's own (`$12F9`, `$1783` ghost eaten, `$19C8`), so
  the record numbers mean the same sounds.
- Her dot is records 10 and 11, both `1C 70 8B 08 00 01 06 00`; her ghost eaten is record 13,
  `56 00 02 0A 07 03 0C 00`.
- The script decrypts `u7` with an address-line and a data-line permutation. Its output equals
  all 4,096 bytes MAME shows at `$3000`. The table is checked by SHA-256 (`c606354d…dc76`). An
  unencrypted `boot4`-style ROM is also accepted if its table has that hash.

**Validation of sound-build-20 and 21** (MAME 0.276, DX 1.0, 334 s of automatic play, against
the same run with the original U29; runtime observations):
- **The game:** every sound command from the video board is identical.
- **Baby Pac-Man's own sounds** (DAC writes from its own code; the replaced engine and the tune
  separated by program counter): 316 windows identical, 33 identical but starting up to 3
  samples later, the only difference the credit (now Pac-Man's).
- **Every effect, frame by frame against the engine model:** no wrong frames in either build,
  including Ms. Pac-Man's dot and ghost records in 21. The siren, frightened and death 1 are
  cut short by the next command, as before.
- **The stack:** as in the table above.
- Unit tests OK: both builds' hashes, the credit against the Pac-Man trace, the stack reset in
  the idle hook, and the hybrid taking only records 10, 11 and 13.

Clips (local, `artifacts/sound/`, from the same automatic game, DX 1.0):
`mame_siren_dots_*`, `mame_ghost_eaten_*` and `mame_credit_*`, each `_original`,
`_sound_build_20_pacman` and `_sound_build_21_hybrid`.

**Still open for Tighe:** the death timing, extra life, the eyes sound and the siren stages, as
listed for sound-build-17.

Not tested: Tighe's listening, and the cabinet.

## Cabinet test of sound-build-17 (2026-12-22)

**Physical observation (Tighe):** sound-build-17's U29, written to an MBM2764 with a GQ-4x4
(write and verify OK in its log), made no sounds at all on his cabinet.

**What was checked afterwards** (runtime observations, MAME, and disassembly conclusions):
- The file is the build's U29 (SHA-256 `b3269e5c…3bb8`, as in its manifest).
- Over 200 s of play, build 17's sound CPU reads and writes exactly the same internal registers
  and no other address outside its RAM and ROM, the same as the original U29. Nothing it does
  depends on a register or address that MAME might treat differently from the board.
- At power-on, U29 sums its 8 KB (`$FA9D`) and stops for good (`$FAB8`, `BNE *`) if the sum is
  wrong, with no sound at all. Then it pulses port 2 bit 0 twice (`$FAE6`, after the ROM and
  RAM tests). Build 17's sum passes in the script's own test and in MAME. Whether port 2 bit 0
  drives an LED on the Vidiot board is not verified.
- Baby Pac-Man's own sounds use unchanged code in build 17, so silence from every sound points
  to the CPU stopping at power-on, or to the chip or its socket, rather than to one effect.
  Hypothesis, not yet narrowed down.

Next: Tighe's checks (the original chip; the original image on the same EPROM type).

## Cabinet test of sound-build-20 (2026-12-22)

**Physical observation (Tighe):** `sound-build-20_2026-12-22_1738`, burned to an MBM2764 with
the GQ-4x4 (buffer checked as build 20), "works great in the cabinet, although the audio seems
overamplified/overdriven". Sound-build-17's chip had made no sound at all. Build 20 starts up
the same way, so that chip, or its programming, is the likely cause (hypothesis); the original
image was not burned as a control.

**The "overdriven" sound, analysis** (MAME runtime observations, then a simulation):
- **Not the level:** average loudness (RMS) of the new sounds is equal to Baby Pac-Man's or
  lower (tune −2.0 dB, siren with dots −0.2 dB, ghost eaten −6.1 dB, credit −5.3 dB). The
  engine's DAC values stay within 5-252 and the tune within 7-248, with no clipping; Baby
  Pac-Man's own sounds use 0-255. On the siren alone, the DAC spread is 20.7 in build 20
  against 64.5 in the original.
- **Not the bass:** the bass change affects only the start tune.
- **Uneven sample timing (likely cause):** DAC writes in the background engine come every 99
  cycles, but every 32nd gap is 144 cycles (the frame check) and once per frame 384 cycles (the
  pitch update). The waveform stops during those gaps. Simulated from Pac-Man's waveforms, the
  share of energy below 4 kHz that is not a harmonic of the note:

  | Sound | Even timing | Build 20 timing | Phase caught up after each gap |
  |---|---|---|---|
  | Siren (wave 6), 420 / 700 Hz | 0.2% / 0.2% | 5.1% / 12.9% | 0.8% / 1.6% |
  | Dot (wave 2), 420 / 700 Hz | 3.7% / 7.6% | 44.0% / 60.3% | 5.8% / 12.4% |

  The "even timing" column also shows the effect of the 8.8 kHz sample rate itself (aliasing),
  which is small for the siren and moderate for the dot.
- **Proposal:** advance each voice's phase after a gap by the samples it missed. Not built yet.

## Even sample timing, and the new hybrid: `sound-build-22_2026-12-22_2001` and `sound-build-23_2026-12-22_2001`

**Request (Tighe, 2026-12-22):** make the timing fix on build 20; change the hybrid to Pac-Man's
sounds except the scared-ghost and ghost-eaten sounds, which are Ms. Pac-Man's ("The MS pac-Man
dot eating sounds don't line up with the eating quite right").

**Variants** (`VERSION` "sound-5"):
- **sound-build-22, Pac-Man:** build 20 with even sample timing.
- **sound-build-23, hybrid:** the same, with Ms. Pac-Man's records 7 (frightened) and 13 (ghost
  eaten). Disassembly conclusion: Ms. Pac-Man sets the frightened request with Pac-Man's own
  code (`$1AC1`, `SET 5,($4EAC)`), so record 7 is her frightened sound. It differs from
  Pac-Man's in one byte: the base frequency rises by 2 on each repeat.

**Design (even timing).** Simulation first, using Pac-Man's waveforms:
- The holds themselves cause most of the roughness, not only the phase. One long compensated
  hold per frame barely helped the siren (5-10%). Several short holds with exact catch-up did:
  two holds of 3 samples per frame gave 1.5-4.1% on the siren and about 10% on the dot.
- So samples now sit on a fixed grid (99 cycles in the background engine, 54 in the stand-alone
  engine). The frame update is done in pieces between samples: voice A (with the frame count and
  any new request), then voice B.
- Each piece reads the 6803's free-running counter (`$09`) at its start. At its end, it moves
  every voice's phase on K steps and waits on the counter until it has taken exactly K sample
  periods. Normally K = 3 (background) or 5 (stand-alone), on a short fixed path. A piece that
  runs longer (a new effect starting) counts its own K.
- A frame is 149 background periods (60.67 Hz) or 273 stand-alone periods (60.71 Hz).
- To make the pieces short enough:
  - the volume step uses a 32-byte table at `$E8D7` (free bytes in the original program);
  - the volume is recomputed only when it changes (flag at RAM `$E8`);
  - the 8-byte record is copied 2 bytes at a time.
  The stand-alone engine and the takeover table moved after the tune at `$FE00`.

**Validation** (MAME 0.276, DX 1.0; runtime observations):
- **DAC timing** (125 s): nearly all background samples are 99 cycles apart. Frame pieces give
  389 cycles (3 periods plus 1, target 396; the counter wait decides in 16-cycle steps). Longer
  gaps remain for new effects (about 6 samples) and for Baby Pac-Man's command interrupts (its
  handler reads the two nibbles, then the takeover search runs). Stand-alone pieces give 330
  cycles (target 324).
- **Pitch:** the siren's first frames are 422, 469, 515, 563, 609, 657, 703, 750, 797, 844 and
  890 Hz, against Pac-Man's 422 … 891 Hz. Frame period: median 16.470 ms (Pac-Man 16.500).
- **Effects, frame by frame against the engine model** (334 s): no wrong frames in either build,
  except one frightened run that restarts on a new `$16` command.
- **Baby Pac-Man's own sounds:** in this run the game diverged from today's original-ROM run at
  102.6 s (889 against 1,003 commands). Builds 17, 22 and 23 all follow the 1,003-command game,
  and the original ROM followed it in the build-17 session. Hypothesis: MAME's scheduling
  between the CPUs depends slightly on the sound CPU's activity; the automatic player has no
  random element. Results:
  - before 102.5 s, against today's original run: commands identical; 112 windows identical
    (14 within 2 samples); only the credit differs;
  - the whole run, against sound-build-17 (same game): commands identical (1,003); all 353
    windows identical.
- **The stack:** low point `$F1` (original video) and `$F6` (DX) over 550 s, back to `$FF`.
- **Register access:** the sound CPU now also reads `$09`/`$0A` (the free-running counter). It
  writes no new register.
- Unit tests OK: both hashes, the volume table, the hybrid taking only records 7 and 13.

Not tested: Tighe's listening, and the cabinet.

## Cabinet test of sound-build-22, and the hybrid on build 20's engine: `sound-build-24_2026-12-22_2018`

**Physical observation (Tighe, 2026-12-22):** "20 sounds better than 22, when just the siren is
playing there is static in 22."

**Analysis:**
- MAME shows build 22 doing what it was designed to do. During the siren alone, it uses the same
  set of DAC values as build 20, and its only long gaps are the two 389-cycle frame pieces.
- **Hypothesis:** the catch-up is the problem. After each 3-sample hold the waveform jumps 3
  steps, about a third of its period at the siren's top (890 Hz), twice per frame (121 times a
  second). Build 20's pauses only stall the waveform. The simulation's off-harmonic measure
  favoured 22, but Tighe's listening on the cabinet outranks it.
- **Decision:** go back to sound-build-20's engine. The even-timing code stays in the history
  (commit `d514f3e`, sound-builds 22 and 23); 22 and 23 are superseded.

**sound-build-24, hybrid** (`VERSION` "sound-6", the sound-4 engine): Pac-Man's sounds with
Ms. Pac-Man's frightened (record 7) and ghost-eaten (record 13) sounds, as asked for 23. The
script's Pac-Man variant is again byte-identical to sound-build-20
(`a17f421a…54b6`).

**Validation of sound-build-24** (MAME 0.276, DX 1.0, 334 s; runtime observations):
- commands and Baby Pac-Man's own sounds: all 353 windows identical to sound-build-17 on the same
  1,003-command game; before the 102.6 s split, identical to today's original run apart from the
  credit;
- effects: no wrong frames against the model, except a frightened run restarted by a new `$16`;
- unit tests OK (hash, records 7 and 13 only).

U29 checksum (GQ-4x4) 00FF, CRC32 `AEDCEF30`. Not tested: Tighe's listening, and the cabinet.

## Ms. Pac-Man's frightened sound restarts when a ghost is eaten: `sound-build-25_2026-12-22_2036`

**Physical observation (Tighe, 2026-12-22):** in sound-build-24, if the scared-ghost sound plays
long (eating a bunch of ghosts), it drifts away from how it sounds in Ms. Pac-Man.

**Cause** (disassembly conclusions):
- Ms. Pac-Man's record 7 raises its base by 2 on every repeat (8 frames) and repeats forever, so
  the sound keeps rising.
- In her game, eating a ghost sets voice 2's eyes request (`$128B`, bit 6). The engine plays the
  highest request, so the eyes sound replaces the frightened sound. When the eyes are home, the
  bit is cleared (`$1112`), and the frightened sound starts again from its first frame. Each
  ghost eaten therefore restarts her rising sound.
- Baby Pac-Man sends nothing when the eyes are home (runtime observation: after `$19` the next
  commands are dots, `$15` or `$16`), and in build 24 the frightened sound kept rising.

**Change (hybrid only):** when a ghost-eaten request is accepted while the frightened sound is the
background, the frightened effect is started again from its first frame. Her game waits until
the eyes are home; this restarts at the ghost eaten. The Pac-Man variant is unchanged and still
byte-identical to sound-build-20 (Pac-Man's frightened record does not rise).

**Validation** (MAME 0.276, DX 1.0, 334 s; runtime observations):
- each of the 17 ghosts eaten restarted the frightened sound 2-19 ms later (within one frame);
- the frightened sound, split at each restart (29 pieces), matches Ms. Pac-Man's record frame by
  frame; every other effect matches the model;
- Baby Pac-Man's own sounds: all 353 windows identical to sound-build-17 on the same game;
- unit tests OK.

U29 checksum (GQ-4x4) and CRC32: `F5FF 4564160E`. Not tested: Tighe's listening, and the cabinet.

## Ms. Pac-Man's eyes sound for a fixed time: `sound-build-26_2026-12-22_2047`

**Request (Tighe, 2026-12-22):** play the eyes-returning sound after the ghost-eaten sound, then
reset the scared-ghost sound; "just play the eyes returning sound for a fixed amount of time like
1-3 seconds". Baby Pac-Man sends no command when the eyes are home, so the time is fixed.

**Design (hybrid only):**
- Ms. Pac-Man's record 8 (voice 2 effect 6, the eyes; `36 07 87 6F 00 00 04 00`) is taken
  from her table as well.
- A ghost-eaten request accepted while voice A plays the frightened or eyes sound starts a wait.
- When the ghost-eaten sound is over, voice A plays the eyes sound for 121 frames (2.0 s,
  `EYES_FRAMES`). Then the frightened sound starts again from its first frame.
- The code is two subroutines after the tune (`$FE00` block), called from the background
  engine. The Pac-Man variant is still byte-identical to sound-build-20.

**Validation** (MAME 0.276, DX 1.0, 334 s; runtime observations):
- for every ghost eaten (17), the ghost-eaten sound ended at +0.47-0.48 s, the eyes sound began
  at +0.50-0.52 s, and the frightened sound restarted at +2.50-2.52 s;
- the eyes and frightened pieces (28 and 22) match Ms. Pac-Man's records frame by frame;
- Baby Pac-Man's own sounds: all 353 windows identical to sound-build-17 on the same game;
- unit tests OK.

**Difference from Ms. Pac-Man:** when the frightened time ends while the eyes sound plays, Baby
Pac-Man sends the siren command (`$15`), which ends the eyes sound (seen 7 times). In her game
the eyes sound has priority over the siren until the eyes are home.

U29 checksum (GQ-4x4) D5FF, CRC32 4B44C92D. Not tested: Tighe's listening, and the cabinet.

## Release: Baby Pac-Man DX Sound 1.0 (2026-12-22)

**Acceptance (Tighe, 2026-12-22):** "OK Awesome version 20 and 26 are great! Let's make them
official". He ran sound-build-20 on his cabinet earlier ("works great in the cabinet"). This
record does not state whether his verdict on 26 followed MAME or the cabinet.

| Version | Build | U29 SHA-256 | CRC32 | GQ-4x4 checksum |
|---|---|---|---|---|
| Pac-Man | `sound-build-20_2026-12-22_1738` | `a17f421a…54b6` | `c44b28b2` | `00FF` |
| Hybrid | `sound-build-26_2026-12-22_2047` | `5568481b…c6a5` | `4b44c92d` | `D5FF` |

**Distribution:** `Releases/BabyPacManDX-Sound-v1.0.zip` holds `make_sound_rom.py`, README.txt
(from `Releases/SOUND_README.md`) and CHECKSUMS.txt (also `Releases/SOUND_CHECKSUMS.txt`). No
ROM data and no patch file: the new U29 contains Pac-Man and Ms. Pac-Man data, so it is built
from the user's own ROMs. `tools/release/make_sound_release_zip.py` writes the zip reproducibly.
It refuses to build if the script no longer makes the two accepted builds, or if the README's
checksums are wrong. `tests/test_sound_release.py` checks the zip.

The packaged script, unpacked in a fresh folder, made both accepted U29s from MAME's
`babypac.zip`, `puckman.zip` and `mspacman.zip`. Python: nothing newer than 3.8 is used, but it
was run only on 3.13.

## Pac-Man's eyes sound in the Pac-Man version: `sound-build-27_2026-12-22_2057`

**Request (Tighe, 2026-12-22):** "I didn't realize that pac-man had returning eyes sounds as
well and that Baby was missing them, can you do the same thing to build 20 that you did to 26,
but use the Pac-Man returning eyes sound?"

**Change** (`VERSION` "sound-9"): the eyes code of sound-build-26 now runs in both versions.
- **Pac-Man version:** after a ghost-eaten sound, Pac-Man's own record 8 (voice 2 effect 6, the
  eyes; `40 70 FA 10 00 00 0A 00`) plays for 2.0 s, then Pac-Man's frightened sound starts again.
  In Pac-Man the eyes request (`$128B`) and its clearing (`$1112`) are the same code as in Ms.
  Pac-Man.
- **Hybrid:** unchanged, still byte-identical to sound-build-26.

**Validation of sound-build-27** (MAME 0.276, DX 1.0, 334 s; runtime observations):
- for 15 of the 17 ghosts eaten, the eyes began at +0.5 s and the frightened sound restarted
  2.0 s later. The other two were eaten while eyes already played, and the eyes restarted after
  their ghost-eaten sound;
- frightened (22 runs) and eyes (16 runs, one restarted by a second ghost) match Pac-Man's records
  frame by frame; all other effects match;
- Baby Pac-Man's own sounds: all 353 windows identical to sound-build-17 on the same game;
- unit tests OK. The released Sound 1.0 zip is still tested against its own script, which still
  makes sound-builds 20 and 26.

U29 checksum (GQ-4x4) `D5FF`, CRC32 `e6ec191a`. Not tested: Tighe's listening, and the cabinet.
Not released: Sound 1.0 is unchanged.

## Release: Baby Pac-Man DX Sound 1.1 (2026-12-22)

**Acceptance (Tighe, 2026-12-22):** "Yes 27 is perfect! Update it!" This record does not state
whether he listened in MAME or on the cabinet.

| Version | Build | U29 SHA-256 | CRC32 | GQ-4x4 checksum |
|---|---|---|---|---|
| Pac-Man | `sound-build-27_2026-12-22_2057` | `025ab2ad…dda5` | `e6ec191a` | `D5FF` |
| Hybrid | `sound-build-26_2026-12-22_2047` | `5568481b…c6a5` | `4b44c92d` | `D5FF` |

New in 1.1: Pac-Man's returning-eyes sound in the Pac-Man version. `Releases/BabyPacManDX-Sound-v1.1.zip`
replaces the 1.0 zip in `Releases/`; Sound 1.0 stays at tag `sound-v1.0`. The packaged script,
unpacked in a fresh folder, made both builds. Tag `sound-v1.1`.

**Cabinet test (2026-12-23), physical observation:** Tighe ran `sound-build-27_2026-12-22_2057`
(Sound 1.1, Pac-Man version) with `dx-font-build-01_2026-12-22_2329` on his cabinet: "everything
works great!"
