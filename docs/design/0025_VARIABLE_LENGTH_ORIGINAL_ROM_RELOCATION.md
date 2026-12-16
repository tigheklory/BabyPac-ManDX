# Prompt 0025 — Variable-length original-ROM relocation

Prompt ID: `BABY-PAC-MAN-DX-TIGHE-USE-ONLY-INCREMENTAL-NO-REUSED-UNIQUE-PROMT-ID-0025`
Date: 2026-12-16 (America/New_York)

## Result

Original Baby Pac-Man code and an original pointer table now move because instructions
around them changed length. One instruction grows by a byte at `$8300`, another sequence
shrinks by a byte at `$8423`, and the 289 original bytes between them (`$8302-$8422`)
move up one address. References were found and repaired automatically. The image is still
32 KiB, and only U9 differs from the original.

| Item | Value |
|---|---|
| Output combined Vidiot SHA-256 | `da385ba11c6a085311de3b7d0ec6fa0f0a31e87d90831fad01fb5716b9aa0b7e` |
| Output U9 SHA-256 | `37fea107d1e998320b818121707d16aea629c97a638a9890af6c359485329bcb` |
| Output MAME archive SHA-256 | `f1268fa139592689ad0e7b7cf1261a9c93b59b28b821549d6e2a4c266340e867` |
| Input combined Vidiot SHA-256 | `78be881c35477f75d534e59b108a2954d580565b41b277818dc250e0b30c1f9e` |

In MAME, moving the code had no observable effect. The contraction adds three CPU cycles
each time setup state 0 runs, and that timing change makes the recorded WAV differ from
stock. "Execution timing" and "MAME validation" below separate the two effects.

Not established: manual gameplay (Tighe's test is pending) and physical cabinet behavior.

## Selected region

`$82DD-$82EC` dispatches through a five-entry table at `$835F`. It drives the attract
sequence: state 0 draws `TOP EIGHT PLAYERS`, state 1 the title and `INSERT COINS`, and
states 2-4 the instruction pages. It is foreground code, not interrupt code.

```text
82DD  8E 83 5F     LDX  #$835F        ; table base
82E0  A6 C8 39     LDA  $39,U
82E3  81 04        CMPA #$04
82E5  23 04        BLS  $82EB         ; index bounded to 0-4
82E7  4F           CLRA
82E8  A7 C8 39     STA  $39,U
82EB  48           ASLA
82EC  AD 96        JSR  [A,X]
...
835C  7E 81 3E     JMP  $813E
835F  83EB 8369 847A 844B 844B        ; pointer table
8369  ...                             ; state 1 handler
83EB  8D 39        BSR  $8426         ; state 0 handler
```

It was chosen because it contains a real pointer table, two handlers that the table
points to, branches inside the window and branches crossing both edges. Each of its 294
bytes is executed or read by the dispatcher in both MAME scenarios.

## Replacements and why they are equivalent

| Original | Output | Size | Cycles |
|---|---|---:|---:|
| `$8300` `A6 42` `LDA $02,U` (5-bit offset) | `$8300` `A6 C8 02` `LDA $02,U` (8-bit offset) | +1 | 5 -> 5 |
| `$8423` `86 4B 39` `LDA #$4B` / `RTS` | `$8424` `20 51` `BRA $8477` | -1 | +3 |

- **Expansion.** Both encodings load the same address into A and set the same flags.
  Only the stored form of the offset differs.
- **Contraction.** `$8477-$8479` already contains the identical original bytes `86 4B 39`.
  `BRA` changes no register, flag, stack or data memory, so the same two instructions
  then run and return to the same caller.

The builder proves both from decoded instructions. It rejects a changed offset, register
or opcode, and a tail that is not byte-identical. No unclassified byte was used as space.

## Address shifts and reference repairs

| Original range | Output range | Shift |
|---|---|---:|
| `$8000-$82FF` | same | 0 |
| `$8300-$8301` | `$8300-$8302` | replaced, +1 byte |
| `$8302-$8422` | `$8303-$8423` | +1 |
| `$8423-$8425` | `$8424-$8425` | replaced, -1 byte |
| `$8426-$FFFF` | same | 0 |

| Reference type | Repaired | Verified, no change needed |
|---|---:|---:|
| Immediate 16-bit pointer (`$82DD LDX #$835F` -> `#$8360`) | 1 | 0 |
| Dispatch-table entries (`$83EB` -> `$83EC`, `$8369` -> `$836A`) | 2 | 3 |
| Short branches crossing an edge (`$82FE BNE`, `$83EB BSR`) | 2 | 0 |
| Short branches whose source and target moved together | 0 | 11 |

The new `BRA` is encoded separately, from the original identity of its target. No `JSR`
or `JMP` in the ROM targets the moved window, so none needed repair.

Compared with 0019, this is the first original-ROM use of unequal-length replacement, a
moved pointer table, interior targets, immediate pointer repair and relative-branch repair.
Long branches, PCR operands, relative dispatch tables and moving vectors still have only
synthetic-fixture coverage.

## Why the reference inventory is complete for this window

A static reference is either a 16-bit word or a relative displacement. The builder scans
the whole image for both and must explain every candidate:

| Candidate | Count |
|---|---:|
| Words with a value in `$8300-$8425` | 75 |
| - real instruction operand | 1 |
| - dispatch-table entries | 2 |
| - bytes of verified instructions that are not a 16-bit operand | 65 |
| - reviewed data that is not a pointer | 7 |
| Relative decodes from non-code bytes that would reach the window | 1 (reviewed data) |
| Unexplained | 0 |

The eight reviewed records, with evidence, are in the experiment specification. An
unexplained candidate, or a record that no longer matches, fails the build. A MAME read
trace of stock agreed with those records: graphics were read by the `$E31F` bitmap copier,
maze record `$ECC7` by byte-wide readers and the `$BF18` table by `$BEF4`. The records at
`$85EA`, `$98FA` and `$EC4F` were not read in that run (other than by the checksum), so
their evidence is from disassembly only. Apart from the reset checksum loop, the only data reads of the window came from `$82EC`.

**New finding.** `JSR [,X]` at `$9550` dispatches through a four-entry table at `$9554`
(`$957A`, `$956D`, `$9565`, `$955C`). Ghidra had not resolved it, so `$955C-$95C0` was
listed as unclassified but is code. Adding the table raises verified code from 13,966 to
14,067 bytes. The Ghidra project was not changed. With it, all ROM dispatch tables reached
by verified code are declared: `$835F`, `$865A` (41 entries) and `$9554`. An undeclared
computed jump fails the build.

This proves completeness for this window only, not for the whole ROM.

## Execution timing

- The expansion costs nothing: indexed `LDA` takes 5 cycles with either offset size.
- The contraction adds 3 cycles, once per state 0 call. In the observed attract sequence
  that was at frames 580 and 3679, about 52 seconds apart.
- Neither replacement is between paired VDP accesses, in a masked-interrupt section or in
  the IRQ handler. Moved instructions keep their original cycle counts.
- The added delay shifts later foreground work relative to the video interrupt and to the
  free-running MC6803.

## Checksum

The original reset test requires each 8 KiB member to sum to `$FF`. After relocation U9
summed to `$F1`. Its compensation byte at `$8000` was re-encoded from `$EE` to `$FC`. The
diagnostic code is unchanged and passes in MAME. U10, U11 and U12 needed no repair.

## Byte accounting

Every input and output byte has one record. All 32,768 of each are accounted for.

| Status | Bytes |
|---|---:|
| Unchanged | 32,468 |
| Relocated, same value | 283 |
| Re-encoded (references 11, checksum 1) | 12 |
| Replaced in place (3 changed, 1 same value) | 4 |
| Inserted | 1 |
| Removed | 1 |

288 physical addresses hold a different value from the original. All are accounted for.

## Implementation

- `mc6809_relocator.py`: replacements may carry their own references, encoded after the
  final layout is known. Placeholders must be zero. References into the middle of a
  replaced instruction are now rejected; previously they would have been mis-mapped.
- `mc6809_decoder.py` (new): strict decoder with lengths, targets and cycle counts.
- `reference_discovery.py` (new): code traversal, candidate scan and Ghidra cross-check.
- `build_variable_relocation.py` (new): equivalence proofs, build, audit. An existing
  output directory can be reproduced but never replaced.
- `bpdx_regression.lua`, `validate_0025.py` (new): MAME capture and comparison.
- `specs/semantic/experiments/0025_variable_setup_dispatch.json`: the experiment.

Cody's remapper architecture is unchanged. The extended engine reproduces the complete
0019 artifact tree byte for byte.

## Static verification

| Check | Result |
|---|---|
| Whole-program comparison: follow all code in both images | 6,170 retained instructions match one-to-one |
| LWASM reassembly of the full image from labels | Identical except the checksum byte, as expected |
| F9DASM decode of the moved window | All 118 instructions agree |
| Ghidra cross-references into the window | 12 control-flow and 2 dispatch references agree |
| MPU, sound, U10, U11 and U12 ROM members | Byte-identical |
| Second and third builds | Identical artifact trees |
| `stock`, `classic_plus`, `dx` | Still the original image |
| Unit tests | 24 pass |
| Existing ROMs and artifacts (235 files) | Hashes unchanged |

## MAME validation

MAME 0.276 ran the Prompt 0019 maze scenario (6,200 frames) and Antigravity's extended
scenario (6,400 frames) with isolated configuration and NVRAM. Unlike the 0021 traces, the
captures hold every U7 PIA write and every DAC write, unfiltered, plus all 1 KiB of RAM per
frame, and pixels and VRAM every 30 frames. They record frame numbers, not exact cycles.

Stock was run twice with identical results, and its WAV hashes equal those in report 0021.

**Effect of relocation alone.** A timing-control ROM keeps the original layout but adds the
same 3 cycles. It and the relocated ROM produced byte-identical WAV, DAC, PIA, pixel, VRAM
and NVRAM captures in both scenarios. Their RAM differed only in stacked addresses that
point into the moved code, each by the expected one byte.

**Difference from stock, caused by the 3 cycles:**

| Measurement | Maze | Extended |
|---|---|---|
| WAV byte-identical to stock | **No** | **No** |
| Largest loudness change in any 100 ms | 0.12 dB | 1.07 dB (the only window over 1 dB) |
| Ordered U7 PIA write values, including sound commands | Identical (52,081) | Identical (53,881) |
| Largest PIA write shift | 1 frame | 1 frame |
| DAC writes, stock / relocated | 154,118 / 154,118 | 121,370 / 121,371 |
| Player and ghost position records, every frame | Identical | Identical |
| VRAM samples | Identical | Identical |
| Pixel samples that differ | 0 of 206 | 1 of 213 (frame 5640) |
| NVRAM | Identical | Identical |

A few other RAM bytes differed for at most three consecutive frames and then matched again,
consistent with frame-end samples landing inside an interrupt handler.

The WAV comparison does not show that the audio is indistinguishable by ear. Tighe's
listening test decides that.

| Scenario | Stock WAV SHA-256 | Relocated and timing-control WAV SHA-256 |
|---|---|---|
| Maze | `bf482a113b5df5730a011839589c3c75dfd3cba8aed49372766ff0d5ca9bd983` | `5ad2b9bf4907e60c069b41869fd98a9b785be3252fd3635be0c396ff2b4339f2` |
| Extended | `9175b89a92d77319974aaef62e36269b38fe3c3a518b26dfa557c2cdbadd2ca0` | `7cc2fe97d35d1cb97aee264f1bf23781d2b1ae4addf4508f2406d77e47fbd6f7` |

## Build and validate

```sh
make semantic-relocation-0025
make mame-validate-0025
```

Ignored artifacts are in `artifacts/semantic/experiments/0025-variable-setup-dispatch/`:
`roms/`, `mame-roms/babypac.zip`, `video_8000.bin`, forward and reverse maps,
`byte_provenance.jsonl` (every output byte), `original_byte_disposition.jsonl` (every
original byte), inventory, repairs, audit and manifest. The MAME result is
`artifacts/analysis/0025-variable-setup-dispatch/comparison.json`.

## Manual gameplay test

```sh
cd /home/tighe/projects/BabyPac-ManDX && mame babypac -rompath "$PWD/artifacts/semantic/experiments/0025-variable-setup-dispatch/mame-roms" -window -skip_gameinfo
```

MAME will warn about a wrong checksum for `891-16-u09.764`. That is expected.

1. Before adding a coin, watch at least 75 seconds of the attract sequence: high scores,
   title, instruction pages, then high scores again. This is the code that moved.
2. Then play a normal game and check maze play, the pinball transition and sound.

## Remaining limitations

- Only `$8300-$8425` is proven. General production relocation stays disabled.
- Short branches that overflow are rejected, not promoted to long form.
- Direct-page ROM references, self-modifying code and undeclared computed targets are
  unsupported.
- The balancing contraction had to be found by hand. Larger features will need a reliable
  source of space, because unclassified bytes cannot be assumed free.
- Any change in cycle count can alter the recorded WAV, so future changes cannot be judged
  by WAV equality with stock alone. A timing control isolates layout errors.

## Recommended next step

After Tighe's manual test, add the `$9554` table to the Ghidra seed data so that code is
classified, then apply the same discovery to a window in the ghost-movement code, where
`classic_plus` changes will be needed.
