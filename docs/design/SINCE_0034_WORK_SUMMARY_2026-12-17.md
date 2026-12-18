# Baby Pac-Man DX: work since the Prompt 0034 document (2026-12-17)

This is a self-contained handover for another assistant (for example ChatGPT) that cannot see
the repository. It covers everything done after `docs/design/0034_LIVE_GHOST_AI_TRACE.md` was
first committed (commit `cc71833`, 2026-12-17 13:45) up to commit `e294c60` (2026-12-17
evening). These items were follow-up requests from Tighe. **None of them has its own prompt ID:
prompt IDs are allocated only by Tighe, so this file deliberately uses none.**

Evidence labels used throughout (project policy, `AGENTS.md`):

- **Verified fact:** from original ROM data, Bally documents, or byte-for-byte checks.
- **Physical observation:** seen by Tighe on his real cabinet. This outranks MAME.
- **Runtime observation:** seen in MAME 0.276. MAME is an implementation, not proof of
  hardware behavior.
- **Disassembly/schematic conclusion:** read from code or drawings, not measured.
- **Proposal** or **hypothesis:** not built or not tested.
- **Unresolved:** open question.

## 1. Project in brief

- **Goal:** replacement ROMs for the Bally Baby Pac-Man video board (the "Vidiot") that run on
  unmodified original hardware: MC6809 CPU, TMS9928A video chip, MC6803 sound CPU, and the
  original pinball MPU, whose ROMs stay unchanged.
- **Video program:** four 8 KiB EPROMs, U9-U12, at `$8000-$FFFF`.
  - The repository distributes authored source and BPS patches, never complete ROM images.
  - Builds go into numbered, never-overwritten folders under `artifacts/semantic/experiments/`,
    and are recorded in `BUILD_HISTORY.md` and `specs/patches/builds.json`.
- **Screen:** mounted portrait. The native TMS9928A picture is 280×216; it appears as 216×280
  after rotation.
- **Owner and tester:** Tighe. His physical testing is the final authority.

## 2. Timeline and commits

| Commit | Time | What |
|---|---|---|
| `cc71833` | 13:45 | Prompt 0034: live ghost-AI trace (the previous document) |
| `2a4384c` | 14:05 | Ghosts leave the house in Pac-Man's order (`namco-ai-build-02`) |
| `d3df8ad` | 14:44 | Tighe's maze 2 in Ms. Pac-Man-like colors (`maze-artwork-build-03`, `namco-ai-build-03`) |
| `47a68f1` | 15:28 | Tighe's maze 3 in its original colors (`maze-artwork-build-04`, `namco-ai-build-04`) |
| (none) | evening | `namco-ai-build-04` burned to EPROMs |
| `e4b765a` | evening | Gameplay recorder at the original resolution |
| `0fa4034` | evening | **First cabinet test: works** |
| `523e96c` | evening | Cabinet observation: energizer and saucer identity reach the video board |
| `e294c60` | evening | Vidiot schematic reading for 27C256 bank switching |
| (this file) | evening | This summary |

Nothing has been pushed. Tighe pushes reviewed commits himself.

## 3. Ghost house release order matches Pac-Man (`namco-ai-build-02_2026-12-17_1401`)

**Background:** Prompt 0032 (`namco-ai-build-01`) gave the four ghosts Pac-Man's targeting,
direction choice and scatter/chase schedule, written in native MC6809 code inside the original
ROM. See `docs/design/0032_NATIVE_NAMCO_GHOST_AI.md`.

**Tighe's first traced session** (`..._2026-12-17_134911`):
- 62 seconds, 448 ghost decisions, 3 markers.
- 0 implementation differences: every decision matched the reference model.
- Tighe confirmed that Binky (red, Blinky's role) behaves correctly.
- He noticed the release order: Binky, Sly, Pippy, Dinky. The unmodified original ROM does the
  same. He asked for Pac-Man's order: Blinky, Pinky, Inky, Clyde.

**Bally's release chain** (disassembly conclusion). There are no dot counters:

| Slot | Released when | Code |
|---|---|---|
| 0 | At the start of a life | `$BBFA` (`ORA #$8F`) |
| 1 | When the IRQ counter `& $3F == $3F` | `$AE65` |
| 2 | After slot 1, slides to `$58`, then `& $1F` | `$B243` |
| 3 | After slot 2 | `$B62B` |

Release flags are the high nibble of `$6008`: `$80` slot 0, `$40` slot 1, `$20` slot 2,
`$10` slot 3.

**The change:** Bally's release code was left untouched. Instead, the personalities and colors
were reassigned to slots so the slots, released in order 0-3, come out in Pac-Man's order:

| Slot | Name | Pac-Man role | Color (TMS9928A) | Scatter corner (col, row) |
|---|---|---|---|---|
| 0 | Binky | Blinky | medium red `$08` | (21, −3) |
| 1 | Pippy | Pinky | magenta `$0D` | (2, −3) |
| 2 | Dinky | Inky | cyan `$07` | (23, 28) |
| 3 | Sly | Clyde | dark yellow `$0A` | (0, 28) |

**Implementation:**
- `specs/ai/0032_namco_ai.asm` is now parameterized with `G_SLY`, `G_PIP`, `G_DIN` and the
  scatter corners `SC0C`...`SC3R`.
- `specs/ai/0032_namco_ai.json` holds the original values. Rebuilding it reproduces
  `namco-ai-build-01` exactly.
- `specs/ai/0034_namco_house_order.json` holds the new slots and `slot_colors`.
- `tools/ai/build_namco_ai.py` regenerates the nine Prompt 0026 color operands.
- Bytes changed from build 01: the 9 color operands, the scatter table, 5 AI operands, and 1
  checksum byte. No code moved.

**Checks** (runtime observations):
- 9-game MAME validation: 1,177 decisions matched, 0 mismatches, 0 missed interrupts.
  The longest interrupt was 9,205 of 14,915 cycles per frame.
- A headless trace of 16,000 frames released Binky, Pippy, Dinky, Sly on every restart.

**Still different from Pac-Man:**
- Release timing uses Bally's counter, about 1.6 s apart, not Pac-Man's dot counters.
- Dinky starts on the right of the house and Sly on the left, the mirror of Pac-Man.

## 4. Tighe's maze 2 in Ms. Pac-Man-like colors (`maze-artwork-build-03_2026-12-17_1437`)

**Request:** maze 2 should resemble Ms. Pac-Man's first maze, with a peach maze and white dots:
- cyan becomes peach (dark yellow);
- green becomes the red nearest to Ms. Pac-Man;
- maze 1 dots stay light yellow.

**Ms. Pac-Man reference colors** (verified, from the `mspacman` color PROM `82s123.7f`):

| Part | Ms. Pac-Man RGB | Used here |
|---|---|---|
| Wall fill | (255, 184, 174) | dark yellow `$A`, Tighe's choice (light yellow `$B` is nearer) |
| Wall outline | (255, 0, 0) | medium red `$8`, the nearest |
| Dots | (222, 222, 255) | white `$F` |

**Artwork policy introduced here:** when Tighe edits an original maze instead of redrawing it,
only his changes are tracked.
- Two layers are tracked: "Tighe's added walls" and "Tighe's removed walls", in
  `artwork/mazes/maze-2/`.
- Original walls and the side tunnel bars are read from the owner's ROM at build time.
- The reconstruction equals his working layer for all 14,004 pixels. Proprietary original
  pixels are therefore never committed.

**Code and specs:**
- `tools/graphics/build_maze_artwork.py`: per-maze color schemes, `edited_walls()`, `--spec`.
- `tools/graphics/import_artwork.py`: diff tracking.
- `specs/graphics/maze_artwork_03.json`.

**Checks** (runtime observations):
- Maze validation: all 16 levels, 0 differences.
- A replayed 17,000-frame game is identical to the base build.
- The original maze 2 has one dot with two pixels in a wall color slot. The validator now
  expects that.

**AI build on top:** `namco-ai-build-03_2026-12-17_1438`. 1,167 decisions matched, 0 mismatches.

**Known visual issue:** Baby Pac-Man and Sly use dark yellow `$A`, the same as maze 2's inner walls.

## 5. Tighe's maze 3 in its original colors (`maze-artwork-build-04_2026-12-17_1525`)

**Request:** Tighe edited maze 3 and kept its colors. All maze 3 levels (3, 6, 9, 12 and 15)
keep the original level color table.

**Tracking:**
- 8,541 of his 10,916 wall pixels are original Bally walls, so only his changes are tracked.
- His layer also contained the 1,128 dot and energizer pixels. These exactly matched the ROM,
  so the importer dropped them.

**Two hardware limits, each resolved by Tighe's choice:**
1. **Hatching.** The hardware stores only the right half of each maze and mirrors it. His
   diagonal hatching leans the same way on both sides. Chosen fix: use the right half
   mirrored, which gives chevrons.
2. **Side tunnel bar.** The bar routine writes one byte per column. Pixel (170, 92) broke that
   rule. Chosen fix: remove the pixel, and its mirror (21, 92) with it.

Both fixes are recorded in `specs/graphics/maze_artwork_04.json` (`mirror_right_half`,
`approved_removals`). The tracked artwork is unchanged.

**Checks** (runtime observations):
- All 16 levels: 0 differences.
- The replay is identical.
- AI build `namco-ai-build-04_2026-12-17_1525`: 1,167 decisions matched, 0 mismatches,
  0 missed interrupts.

**Build hashes** (verified):

| Build | Video image SHA-256 | MAME archive SHA-256 |
|---|---|---|
| `maze-artwork-build-04_2026-12-17_1525` | `0a912ce400a043196731324e55efa38a06f8107b65cbe49cd563f7196fc44c59` | `883e222ef5c5213ef7089360328ddd82c3172505d6035fd0fcfa7b0e2b6dc804` |
| `namco-ai-build-04_2026-12-17_1525` | `a12c2872d42d989f565634e9783927b14669d1bf02d90c655f73b677ce13b73f` | `d77cf6cb826030d61c8f3496a7581e65e6c1912c4086759c9ec54c276375cd34` |

## 6. EPROMs burned for `namco-ai-build-04`

**Chips:** Fujitsu MBM27C64-30, date code 8540. **Programmer:** GQ-4x4.
- The generic 27C64 device setting failed: "Write failed, Address=0x000000, Buffer=0x0A
  Device=0xFF".
- Selecting **MBM2764** (21 V programming) worked.

Each chip was blank-checked, written and verified. Its buffer dump matched the file at several
offsets (verified):

| Socket | File | CRC32 | 16-bit byte sum | SHA-256 |
|---|---|---|---|---|
| U9 | `891-16-u09.764` | `441f29f8` | `C2FF` | `1efceff2b9f47beb8c68406785e47ad3266b1457cbfaa61f191cb41f5c8291fc` |
| U10 | `891-11-u10.764` | `562099cc` | `21FF` | `927e5686954f1221258c03a4d0f297abe487bebc9653fb250a024bd9b8da28a1` |
| U11 | `891-05-u11.764` | `69940b7f` | `B7FF` | `6a77df4a7ed35a4aed69502e5da11e010279b182a2fb78b9a144fda614760418` |
| U12 | `891-06-u12.764` | `7fddbab2` | `FCFF` | `4ed0ae5709ef4dd39ea8e1054e8c70d64dee5614e0261d635c2347440ba5467b` |

## 7. First cabinet test: it works

**Physical observation, Tighe:** `namco-ai-build-04` on his real Baby Pac-Man cabinet "works
100%".
- This is the first real-hardware result for any DX build.
- A photo shows maze 1 with light yellow dots and the four ghosts in their assigned colors.
- He did not give an itemized list of what he exercised.
- The open question from Prompt 0030 was whether the AI's changed ghost paths reorder messages
  to the pinball MPU in a harmful way. It is recorded as "no problem shown", not as
  specifically measured.

## 8. Energizer and saucer identity reach the video board

**Physical observation, Tighe:** the video side shows each energizer (1-4) and each saucer
(left/right) separately, matching the one activated on the playfield. This overrides earlier
bounded negative evidence from MAME captures (Prompt 0001), which saw no message for energizers
1 and 4 or the saucers. The bytes or bits that carry this information are still **not decoded**.

**Runtime observations in MAME** (the energizer search was stopped at Tighe's request, so this
is incomplete):
- The game starts in the maze. Pinball mode begins when Baby Pac-Man leaves through an escape
  lane. The right flipper puts the ball in play, and the outhole returns to the maze.
- The Vidiot keeps earned energizers in `$6042` bits 4-7. The pinball-mode screen shows four
  energizer boxes numbered 1-4.
- Lane results:
  - **R. Top Loop Lane** (MAME key D) set `$6042` to `$88` and lit energizer box 1.
  - A following **L. Top Loop Lane** (key E) set `$99` and lit box 4. Before the right lane, the
    left lane did nothing.
- Drop targets (pulsed or held down), inside lanes, outlanes, spinners and rebounds earned no
  energizer 2 or 3 in these probes.
- The game's attract text: "TO EARN ENERGIZERS ... SPELL PACMAN, LOOP HOOP BALL".
- Tighe's playfield photo:
  - "BALL SPOTS ENERGIZER 1 OR 4 THEN 2 LETTERS"
  - "TARGET SPOTS ONE LETTER"
  - "SAUCER QUALIFIES MAZE"

**Hypothesis:** energizers 2 and 3 come from spelling PACMAN, with letters spotted by the drop
targets. This is unresolved.

**MAME 0.276 playfield keys** (verified from the running driver):

| Key | Switch |
|---|---|
| N, M, L, K, J | Drop targets 1 (left) to 5 (right) |
| D, E | Top loop lanes, right and left |
| I, H | Inside lanes, left and right |
| F, G | Tunnel and fruit outlanes |
| P, O | Left and right maze saucers |
| X | Outhole |
| A | Rebounds |
| C, B | Spinners, left and right |
| Right Shift | Right flipper end-of-stroke switch |

**MAME Lua lesson:** the subscription returned by `emu.add_machine_frame_notifier` must be kept
in a global, or it is garbage-collected after the first frame.

## 9. Gameplay recorder and video exports

**Recorder:** `tools/mame/record_gameplay.sh`, run with `make record-gameplay [BUILD=...]`.
- It runs normal play with MAME `-aviwrite`.
- The AVI is the native 216×280 picture, every frame at 59.92 fps, uncompressed RGB, with 48 kHz
  stereo sound.
- Afterwards ffmpeg makes a lossless copy: H.264 RGB at `-qp 0` with FLAC audio.
- The copy is checked against the AVI frame by frame and by a sound hash. `--drop-raw` deletes
  the AVI only if the copy matches.
- Output goes to `artifacts/recordings/<build>_<time>/`, which is not tracked by Git.

**Bug found and fixed:** the first comparison hashed bgr24 frames against planar RGB. That made
it report a false mismatch on real footage; blank frames matched by coincidence. Both sides now
decode to rgb24 first.

**Tighe's first recording** was 5:46. Two exports were made from it:
- **Trimmed:** the first 10 seconds cut, exactly 600 frames. The cut needed a re-encode at
  `-qp 0`, because a stream copy can only start on a keyframe. The remaining 20,157 frames are
  pixel-identical to the source.
- **Twitter/X:** `gameplay_twitter.mp4`.
  - 864×1120, a 4× nearest-neighbor scale. Integer scaling keeps pixels sharp, and a 4×4 block
    per pixel keeps 4:2:0 color from bleeding.
  - H.264 High, yuv420p, BT.709, CRF 16, AAC 192 kbps, `+faststart`.
  - 13 MB.
  - Note: free X accounts limit video to about 2 min 20 s, and this export is 5:36.

## 10. Feasibility: animated (directional) ghost eyes

**Not started.** This is an analysis only.
- **Requirement:** 4 directions × 2 body frames = 8 ghost patterns. There are 2 today, so 6
  more are needed (Tighe's count).
- **Pattern slots, the binding limit** (verified and disassembly conclusion):
  - The TMS9928A holds 64 sprite patterns of 16×16, copied from ROM `$F4C2` into VRAM `$3800`
    by `$80F0` and `$9039`.
  - All 64 are in use: Prompt 0030 took the last 4 that were never displayed.
  - The only candidates to borrow are the title and initials-entry patterns `$D0-$E8` and `$FC`.
    This is only possible if they can be swapped in during play and restored for attract mode;
    when those copy routines run is not yet established.
- **ROM space:**
  - 6 × 32 bytes = 192 bytes of art. Known free ROM is about 110 bytes, in fragments
    (`$9FEA` 22, `$BFED` 19, `$E346` ~45, plus scattered `$FF` left after the AI code).
  - **Proposal:** store only the eye rows that differ and compose the patterns at maze start,
    about 60-80 bytes plus about 40 bytes of code.
  - Direction selection is cheap, because each ghost record already holds its direction byte.
- **Color limit (verified):** each sprite has one color, so eyes remain holes that show the
  background. Pac-Man-style white eyes with blue pupils would need a second sprite per ghost.
  With Baby Pac-Man plus four ghosts, that would exceed the four-sprites-per-line limit, so
  they would flicker and drop out. Not recommended.

## 11. Bigger program space for a future "DX Plus" (wizard modes and more)

**Schematic reading of W-1283 rev. C** (Bally manual; full notes in
`analysis/deployment/27C256_BANKING.md`). Not yet measured on Tighe's board.
- **Address space:** the 74LS155 decoder U15 splits the 6809's 64 KiB into 8 KiB blocks, and
  all of them are used:

  | Address | Use |
  |---|---|
  | `$0000` | MPU latch |
  | `$2000` | PIA |
  | `$4000` | TMS9928A |
  | `$6000` | RAM (1 KiB from two 2114 chips, aliased to `$7FFF`) |
  | `$8000-$FFFF` | U9-U12, 8 KiB each |

- **Socket wiring:** the sockets are 28-pin, wired for 2764 with jumper options.
  - Pin 1 (Vpp) is at +5 V.
  - **Pin 26 (A13 on a 27C256) is tied to +5 V on U9-U11.**
  - Pin 27 (A14 on a 27C256) is on a common net on U9-U11; U12 has jumpers E18/E19/E25.
- **Conclusion:**
  - A 27C256 adds no space by itself. If the 8 KiB image is written four times, it works as a
    drop-in.
  - Using the extra 24 KiB per chip needs bank switching: a latch driving pins 26/27, which must
    first be isolated from +5 V, for example with an adapter socket.
- **Proposal:**
  - The latch would capture a write to a reserved address in the RAM alias range `$6400-$7FFF`.
    It needs A10-A15, R/W, E and data lines.
  - Keep U12 fixed (vectors, interrupts, bank-switch code) and bank U9-U11. That gives
    3 × 32 KiB + 8 KiB = 104 KiB.
- **Alternative (proposal):** a One ROM in one socket with firmware that switches banks on reads
  of "hotspot" addresses, in the style of Atari 2600 cartridges. This needs no wires, but whether
  One ROM firmware supports it, or can, is unresolved.
- **Limits a bigger ROM does not change:**
  - 16 KiB VRAM, 64 sprite patterns loaded at once, and 4 sprites per line;
  - 1 KiB RAM;
  - 14,915 CPU cycles per frame;
  - the sound program in U29 (separate MC6803 bus);
  - the original MPU.
- **Recommended path:**
  1. Keep the four-EPROM build as the proven baseline.
  2. Prototype banking in MAME.
  3. Measure pins 1, 2, 20, 22, 23, 26 and 27 and the fitted E-jumpers on the board.
  4. Then choose between the latch adapter and One ROM.

## 12. Write-ups produced for Tighe

- A long and a short summary of how the Pac-Man ghost logic was added to the ROM. Both were
  delivered in conversation and are not committed.

## 13. Open questions and next steps

1. **Energizers 2 and 3:** the exact playfield sequence. Hypothesis: spell PACMAN with the drop
   targets.
2. **Message encoding:** which bytes carry energizer and saucer identity.
3. **Animated eyes:** when the title and initials patterns are needed, and whether they can be
   borrowed during play.
4. **DX Plus banking:** board measurements, the One ROM firmware capability, and a MAME
   banking prototype.
5. **House release timing:** still Bally's counter. Pac-Man's dot counters have not been read
   from the Pac-Man program.
6. **Colors:** Baby Pac-Man and Sly share dark yellow with maze 2's inner walls.

## 14. Rules any assistant must follow on this project

- Do not modify the MPU ROMs. Do not add development-only hooks to production ROMs.
- Never commit original ROMs, complete modified ROM images, proprietary extracted art, Ghidra
  databases, bulky emulator output, credentials or machine-specific paths.
- Builds go into new numbered, dated folders and are never overwritten. Record the hashes.
- Label evidence as above. MAME results never override Tighe's physical tests.
- Prompt IDs come only from Tighe, and the ledger and log are append-only.
- Never connect actively driven chip-select or address outputs together. Any hardware wiring
  needs schematic and board verification first.
- Keep the portrait rotation in mind for all TMS9928A geometry.
