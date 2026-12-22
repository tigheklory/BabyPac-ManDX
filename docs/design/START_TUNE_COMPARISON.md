# Start tune: Baby Pac-Man compared with Pac-Man (analysis, 2026-12-22)

Request (Tighe, no prompt ID): the start tune is the same in both games, but in Baby Pac-Man the
pitch and speed are off, so it sounds "bootleg". He asked for the tune to be taken from both games,
as audio and as code, and compared. Nothing was built and no ROM was changed.

Evidence labels follow `AGENTS.md`. MAME 0.276 runs are runtime observations. The Pac-Man
reference is MAME's `puckman` set (the owner's local copy). No Pac-Man data, audio or tables are
committed. The audio clips and scripts are local only, in `artifacts/sound/`.

## How Baby Pac-Man plays the tune

These are disassembly conclusions from U29 (`891-12-u29.764`), the MC6803 sound program.

**Getting the command.**
- The Vidiot sends sound command `$11` at game start. Runtime observation: Vidiot U7 port B
  carried the two nibbles at the start press.
- The 6803 reads it in its input-capture handler (`$FA6F`), two 4-bit halves from port 2, and
  then the dispatcher at `$E191` takes over.
- Table `$E149` maps the command to an internal number and a priority: `$11` gives internal 0 with
  priority 2.
- Table `$E010` entry 0 points to `$F9C4`, the start tune routine.

**The player (`$F9C4-$FA63`).** This is a two-voice wavetable player.
- Each voice has a 16-bit phase (`$8A:$8B` and `$92:$93`) and a 16-bit increment (`$8C:$8D` and
  `$94:$95`).
- The phase's high byte indexes a 256-byte waveform page (`$89` and `$91`).
- Each sample is (voice A + voice B) / 2, written to the DAC at port 1.
- The sample loop takes 72 cycles. Every 128 samples, 30 more cycles advance the duration counter
  (`$84:$85`). At an E clock of 3.579545 MHz / 4, this gives:
  - **12,388.6 samples per second**;
  - a **10.332 ms** duration unit.
- Runtime observation: MAME wrote 49,153 DAC values in 3.97 s, which matches.

**The note table.**
- It's at `$F600-$F7A7`: 53 rows of 8 bytes. Each row is: duration (word), page A, increment A
  (word), page B, increment B (word). A duration low byte of 0 ends the tune.
- Pitch = 12,388.6 × increment / 65,536 Hz.
- Total length 3.968 s.

**The waveforms.**
- The melody uses page `$E9`, a pure sine.
- The bass uses page `$ED`, harmonics 1, 2 and 3 at equal strength.
- There is no volume envelope: notes switch on and off at full level.

**Model check, runtime observation:** a Python model of this player reproduces MAME's DAC output
for the whole tune exactly: 49,152 of 49,152 values.

## Comparison

Pac-Man reference, runtime observation: its sound-chip frequency, volume and waveform registers
were traced every frame in MAME.

| | Pac-Man | Baby Pac-Man |
|---|---|---|
| Notes and rhythm | — | **Identical**: the melody's on/off pattern matches in all 64 half-steps; the bass follows the same pattern |
| Key | about C, +50 cents | **6.27 semitones higher** (melody +624 to +636 cents over 35 aligned notes; bass about +622) |
| Tuning against A440 | about -48 cents | about -21 cents; each game is in tune with itself |
| Step (one eighth note) | 8 frames at 60.606 Hz = **132.0 ms** | 12 units = **124.0 ms**, so 6.1 % faster |
| Length | 4.19 s | 3.97 s |
| Melody sound | near-sine 4-bit waveform, steady volume, short on/off notes | pure sine, steady, same on/off notes |
| Bass sound | waveform strong in the 2nd harmonic; volume falls one step per frame (14 to 7, or to 0 on long notes) | three equal harmonics; **no decay**, held at full level |

So "pitch a little off" is a transposition of just over half an octave. Together with the faster
tempo and the undamped bass, that accounts for most of the difference.

## Proposal: a tune-up in U29 (not built)

1. **Pitch:** rescale all 53 rows' increments by 2^(-626.6/1200), to Pac-Man's key. Table bytes
   only.
2. **Tempo:**
   - replace the two `NOP`s at `$FA08` with `PSHX` and `PULX`, which take 9 cycles instead of 4,
     so the loop takes 77 cycles;
   - this gives 11,586.6 samples per second and a step of 132.6 ms, 0.4 % from Pac-Man;
   - the increments in step 1 are calculated for the new rate.
3. **Bass decay (optional):**
   - split bass notes into rows that step down through pre-scaled copies of page `$ED`;
   - this uses only table changes plus extra waveform pages;
   - U29 has 1,266 free bytes at `$FAFE-$FFEF`, room for about 4 pages.

Before any build:
- Find and keep U29's power-on ROM check. `$FA9D-$FABF` walks a table from `$E000`, and the
  checksum must still pass.
- Check that no other sound uses `$F9C4-$FA63` or `$F600-$F7A7`.
- Replacing U29 is a fifth EPROM, outside the four Vidiot program chips. That's Tighe's decision.

Offline previews were rendered by the verified model, at 48 kHz with sample-and-hold like the
DAC:
- `artifacts/sound/1_pacman_start_tune.wav`;
- `artifacts/sound/2_babypac_start_tune_original.wav`;
- `artifacts/sound/3_babypac_start_tune_tuned.wav`: steps 1 and 2;
- `artifacts/sound/4_babypac_start_tune_tuned_bass_decay.wav`: steps 1-3, with the decay
  approximated;
- `artifacts/sound/compare_all_in_order.wav`.

Check, runtime observation: the tuned preview's first notes measure 67.4 Hz and 1,078 Hz, the
same as Pac-Man's. MAME doesn't model the board's filter and amplifier, so how it really sounds
is for Tighe's cabinet test.

## Packaging and the spare socket (2026-12-22)

**Tighe's direction:** the sound changes are a **separate patch**, for U29 only. It must work with
either game: the original Baby Pac-Man or DX.

- Disassembly conclusion: DX changes only U9-U12, and sends the same sound commands through the
  same port. A U29 patch that keeps the command set is therefore independent of the video ROMs.
- **The ROM test.** Disassembly conclusion: U29's power-on test (`$FA9D-$FABF`) reads a header at
  `$E000`. `$E00C` holds the page count (`$20`, the whole 8 KB) and `$E00D-$E00E` the next block
  (`$0000`, none). The bytes of each block, plus 1, must total 0 mod 256. U29 does: verified fact,
  computed. A patch must rebalance one free byte, or the test hangs at `$FAB8`.
- **What uses the tune.** Only the start tune uses `$F9C4` and the table at `$F600`:
  - one `LDX #$F600`;
  - the routine is reached only through `$E010` entry 0;
  - only raw command `$11` maps to that entry in `$E149`.

**A second ROM socket.**
- Physical observation (Tighe): the sound section has an unused ROM socket.
- Inspectable implementation: MAME's Cheap Squeak map has ROM at `$8000-$9FFF` (mirrored at
  `$A000`) as well as `$C000-$DFFF`, where U29 is loaded (mirrored at `$E000`). For `babypac`,
  nothing is loaded at `$8000`.
- Unresolved:
  - the socket's designator, its jumpers, and which chip type it takes;
  - whether the board decodes it as MAME does.

  These need the Vidiot schematic and the board itself.
- Proposal: the U29 patch should not need the second socket, so it works on any board. The spare
  socket would give 8 KB more for larger sound work, such as more waveforms or voices.

## The spare socket is U30 (schematic reading, 2026-12-22)

- Schematic W-1283 rev. C, read from the manual in `docs/REFERENCES.md` (local scan only): the
  sound section has **U29 ROM** and **U30 ROM**, side by side on the 6803's bus.
- U30 is a 28-pin socket like U29. Pin 2 carries A12, as on a 2764. Its pins 27, 23 and 20 go
  through jumper pads: E39 (to E32/E33), E40 (to E34/E35/E36) and E41 (to E37/E38).
- The address decode, U31 (NAND gates on A14, A15 and E), selects the two sockets. This matches
  MAME's map: `$8000-$9FFF` for U30, `$C000-$DFFF` for U29 (each mirrored).
- Conclusion: U30 takes the **same 8 KB 2764 / 27C64 type as U29**, with the jumpers set for it.
- Unresolved:
  - which E-pads are joined on Tighe's board;
  - the exact jumper settings for a 2764. The scan is low-resolution at the pads.

## Built for listening: `sound-build-04_2026-12-22_1433`

The tool is `tools/sound/build_tune_up.py`; the test is `tests/test_sound_tune_up.py`. Only U29
changes, 172 bytes:
- the 53 rows' increments;
- `$FA08` `PSHX`/`PULX`;
- `$FA5E` jumps to a 27-byte ending at `$FB00`;
- one balance byte at `$FFEF`.

**The ending.** It sets the two voice phases and the last bass increment to the values the
original tune leaves (`$8A:$8B` = `$C000`, `$92:$93` = `$6400`, `$94:$95` = `$0400`). It writes
the DAC's resting value, 75. Two `NOP`s keep the 3-cycle idle loop's phase. The original ending
follows.

**What each superseded build showed.** These are runtime observations; each problem was traced:
- **sound-build-01:** the siren and later sounds differed in their samples. Cause: they start
  from the phase RAM the tune leaves.
- **sound-build-02:** fixed that. The DAC still rested at a different value between the tune and
  the next sound.
- **sound-build-03:** fixed the resting value. The ending's extra cycles moved the idle loop's
  phase, which shifted later sounds by 1-2 µs.

Validation of sound-build-04 (MAME 0.276, runtime observations):
- **Original game, coin and start, 110 s:**
  - the WAV is bit-identical to the original except from 80.204 s to 84.451 s, the tune;
  - the tune measures 67.4 Hz and 1,078 Hz at its first notes, as Pac-Man.
- **DX 1.0, the same inputs:** bit-identical except from 80.205 s to 84.452 s.
- **DX 1.0, 334 s of automatic play with deaths:**
  - the WAV differs only from 16.77 s to 21.02 s, the one tune;
  - all 2,010 sound commands from the video board are identical.
- **Model check:** the tune's DAC stream equals the model's output for the patched table, every
  sample.
- **ROM test:** the power-on test passes. Sound works from power-on, and the boot sounds are
  identical.
- Unit tests OK.

Not tested: Tighe's listening in MAME, and the cabinet.

## Fuller, fading bass: `sound-build-07_2026-12-22_1453`

**Request (Tighe, after listening to sound-build-04 in MAME):** "the tune sounds so much better".
Pac-Man's bass is chunkier and louder relative to the treble, so can it sound more like
Pac-Man's?

**Measured** (runtime observations and computed from the ROMs):
- Pac-Man's bass starts each note at about **0.92** of the melody's loudness, then falls one
  volume step (of 15) per frame.
- Its waveform is strongest at the octave, the 2nd harmonic.
- Baby Pac-Man's bass is at **0.58**, with no fade, and has three equal harmonics.

**Change** (`tools/sound/build_tune_bass.py`; only U29 changes, 1,302 bytes; free space and
the tune's own table and code only):
- **New player.** `$F9C4` jumps to a new player at `$FB00`, 198 bytes.
- **The note table.** It is rewritten at `$F600`, 7 bytes per row, with Baby Pac-Man's own notes
  at Pac-Man's key. The duration unit is 210 samples, 16.48 ms, about one Pac-Man frame.
- **Sample loop.** Each sample takes 70 cycles, about 12,726 samples per second in the mean, as
  measured.
- **Bass volume.** The bass sample is multiplied by a volume (`MUL`). Each bass note starts at
  14/15 and falls by 1/15 per unit, as Pac-Man's does. A repeated bass note restarts at
  half-step 48, where Pac-Man restarts it.
- **Bass waveform.** It is **our own**: harmonics 1-8 in the proportions 0.45, 1.0, 0.55,
  0.40, 0.26, 0.20, 0.14, 0.10, strongest at the octave. Pac-Man's waveform data is not copied.
  The bass starts at 0.90 of the melody's loudness.
- **Melody.** A sine at amplitude 50. Rests use a flat page, so they are silent rather than
  holding a DC level.
- **No clicks.** A bias recalculated every unit keeps the output centred while the bass fades.
- **The ending.** It sets RAM `$84-$98` and the DAC to the values the original tune leaves. One
  `NOP` keeps the idle loop's phase.

**Superseded builds:**
- **sound-build-05:** the end-state table was shifted by one byte, and the pitch was 10 cents
  flat, because the per-unit cycles had not been counted.
- **sound-build-06:** correct, but the idle-loop phase was off.
- **sound-build-08:** two `NOP`s, still off.

**Validation** of sound-build-07 (MAME 0.276, runtime observations):
- **Original game, 110 s:** bit-identical to the original except from 80.204 s to 84.429 s, the
  tune. Sound RAM after the tune is identical apart from two stack bytes below the stack
  pointer.
- **DX 1.0, 110 s:** bit-identical except from 80.20 s to 84.43 s.
- **DX 1.0, 334 s of automatic play:**
  - the WAV differs only from 16.77 s to 21.00 s, the one tune;
  - all 2,010 sound commands from the video board are identical.
- **Pitch:** the first notes measure 539.4 Hz and 134.7 Hz. Pac-Man's are 539.1 Hz and 134.8 Hz.
- **Bass envelope:** traced per frame, it matches Pac-Man's: 14 falling to 0 on long notes,
  14 falling to 7 on short ones, and the same note starts.
- **ROM test:** the power-on test passes, and the boot sounds are unchanged.
- Unit tests OK.

**Listening clips** (local, `artifacts/sound/`): `mame_compare_all.wav` holds Pac-Man, Baby
original, sound-build-04 and sound-build-07, as recorded from MAME.

Not tested: Tighe's listening, and the cabinet.
