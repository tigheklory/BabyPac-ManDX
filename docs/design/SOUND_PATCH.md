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
