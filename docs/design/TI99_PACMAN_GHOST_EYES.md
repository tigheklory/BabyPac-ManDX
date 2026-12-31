# How TI-99/4A Pac-Man shows ghost eyes

Tighe's question (2026-12-30, no prompt ID): how does the TI-99/4A version of Pac-Man deal with
the TMS9918A sprite limit to show colored eyes on the ghosts, with less flicker than DX?

Inputs (not committed):
- Tighe's cartridge image `roms/Pac-Man.rpk`, two 8 KB banks:
  - `c.bin` SHA-256 `d66e0903…2974d1`;
  - `d.bin` SHA-256 `b261be1b…07c6f`.
- MAME system set `ti99_4a.zip`, downloaded from WHTech `System ROMs/MAME` at Tighe's request
  (SHA-256 `5b4dc460…8876003`). MAME 0.276 `-verifyroms`: good.
- `*.rpk` was added to `.gitignore`.

Method: MAME 0.276, headless, scratch nvram and cfg folders. Lua scripts did the following:
- read the video chip's registers through its save-state items;
- read VRAM every frame;
- pressed keys and moved the joystick at random.

The script wrote no CPU memory or VRAM. The scripts and logs are in the session scratchpad and
are not kept.

## Result

| Finding | Evidence |
|---|---|
| Graphics II (bitmap) mode, 16×16 sprites, unmagnified | Runtime observation: registers `02 E2 06 FF 03 3E 03 01` during play |
| The sprite table is at VRAM `>1F00`; sprite patterns are at `>1800`; colors at `>2000`, bitmap at `>0000` | Same |
| Only **five sprites** in play: Pac-Man, then the four ghosts | Runtime observation: 2,932 play frames, always five entries |
| The sprite order never changes (Pac-Man 0; ghosts colors 6, D, 7, 9) | Same: no rotation and no alternate frames |
| One body pattern pair (`>60`/`>64`, the skirt wiggle) for all four ghosts and all directions; the color makes the ghost | Same |
| **The eyes are not sprites.** Each ghost sprite has holes where the eyes go. The game draws white eye pixels into the background bitmap, under the holes. The black pupils are the background showing through. | Runtime observation: pixel comparison of sprite, bitmap and screen at one frame, and the bitmap under every ghost over 2,900 frames |
| The eyes in the bitmap point in four directions | Same: the four most common shapes under the ghosts (5,398 of 10,251 ghost-frames). Other frames overlapped pellets or walls, or had the ghost in the house, frightened or off screen; these were not separated. |
| The fifth-sprite status flag was set in 1 of 2,932 play frames | Runtime observation |

With five sprites, a line drops a sprite only when all five share it. The order is fixed, so then
the last ghost loses that line; nothing takes turns. The eyes come out of the sprite budget
entirely. That is why they never flicker.

The four eye shapes, as found in the bitmap (W = white; offset from the sprite's top-left
corner, rows 0-4):

```text
up             down           left           right
.............. .............. ..WW....WW.... ..WW....WW....
..WW....WW.... .............. .WW....WW..... ...WW....WW...
.WWWW..WWWW... .W..W..W..W... .WW....WW..... ...WW....WW...
.W..W..W..W... .WWWW..WWWW... ..WW....WW.... ..WW....WW....
.............. ..WW....WW....
```

The direction names are a guess from the shapes (pupil holes on the side the
ghost faces). Not checked against the ghost's movement.

## Not established

- How the cartridge code saves and restores the background behind the eyes, and what it does
  when eyes cross a wall or pellet. This needs the TMS9900 code, which was not traced.
- How a bitmap byte with eye white and another ink color (a wall) is colored. Each 8-pixel row of
  a cell has one ink and one background color.
- Whether the bitmap eyes ever lag the sprite by a frame. One single-frame comparison suggested
  the snapshot and the VRAM read were not from the same moment.

## What it means for DX (proposal, not designed or built)

Baby Pac-Man also runs in Graphics II bitmap mode (`0031_MAZE_GRAPHICS_EXTRACTION.md`). The TI
method could therefore apply: drop DX's four eye sprites (9-12), keep holes in the bodies and
draw the eye whites into the bitmap. Eyes would then never flicker or drop out. Questions before
any build:

1. **Interrupt time.** About four ghosts × (restore + save + draw) of a few bitmap bytes, plus
   color bytes, every moving frame. FAST mode already reaches 11,421 of 14,915 cycles.
2. **Does Bally's code read the bitmap?** Eaten pellets, opened escape routes and tunnel bars
   are drawn into the bitmap. If any code reads VRAM back to decide something, eye pixels would
   break it. Unresolved.
3. **Color clash.** Eye whites share an 8-pixel row with walls and pellets. Baby's pellet color
   is white (slot 0), but the walls are not.
4. **Portrait rotation.** Native rows are vertical on the cabinet, so the 8-pixel color groups
   are vertical strips on the screen.
5. **Pupils.** Tighe's eye art would need its pupils as background holes, as on the TI.

Not done: any change to DX; any physical test.

## Follow-up: could DX draw the eyes into the bitmap? (2026-12-30)

Tighe: "I want to explore this creative solution more and see if we could cram it into baby
Pac-Man ... please continue with your investigation and propose an experiment to try this out."

Measured on DX 1.2 stealth `dx-build-21_2026-12-30_1236` in MAME 0.276 with the 0026 automatic
player. The scripts only read memory. Runs: 40,000 and 15,000 frames.

### The game reads the bitmap back (runtime observation + disassembly conclusion)

Every read of the VDP data port was logged with its VRAM address and the reading instruction:

| Reader | VRAM | What it is |
|---|---|---|
| `$E100`, `$E126` | all 16 KB, at power-up only | RAM test |
| `$BC65`, DX `$D5A8`/`$D5C2` | `$1B00` sprite table | the sprite routines; DX's shadow capture |
| `$BF9D` (routine `$BF80`), `$BFCD` (`$BFB0`) | bitmap `$2000-$37FF` | **Baby's pellet test.** `$AA11-$AA3B` tests the pixel at Baby's centre (sprite Y+7, X+8). If it is set, it clears a 2×2 pellet, then `INC $47,U` and `DEC $3E,U` (the pellet count; zero ends the level). |
| `$961F`, `$9637` (routine `$9609`) | bitmap | Reads every pellet position and its mirror twin and packs the bits into RAM: the saved pellet state. Called from `$907D` and `$9104`. Before `$907D` the ghosts are moved off screen (`$A016` with Y=`$CF`). |
| `$959F`, `$95AF` | bitmap | Read-modify-write that draws or clears pellet pixels |

Consequence: an eye pixel under Baby's centre would be eaten as a pellet, and the level would end
one pellet early. Eye pixels present during `$9609` would be saved as pellets. Both need guards.

### Size, color and clash (runtime observation)

- DX's eye art in native coordinates is 9 rows tall and about 5 pixels wide. The portrait
  rotation helps: native rows run along the cabinet's vertical. Each set of eyes covers 1-2
  bitmap bytes per row. Average 9.6 bytes, at most 22.
- Ink under the eye pixels: light yellow `$B` 67% (maze 1's pellet and door color), white 14%,
  dark blue `$4` 13%, then others. Only 88 of 110,308 eye bytes already had white ink. The
  eyes must therefore also change the color byte's ink to white.
- If those bytes were turned white, 89% would change no other visible pixel. 11% would turn
  other visible pixels white too (on average 1.2 pixels): wall or pellet pixels that are not
  under any ghost body.
- Energizers are drawn once and blink by color only. An eye that recolors an energizer's byte
  would fight the blink, and could show an eaten energizer again on restore.

### Budget (estimate, to be measured)

- Each moving ghost needs one combined pass: restore the old bits, save the new ones, draw.
  About 10-22 pattern bytes plus their color bytes, using the VDP's auto-increment down each
  8-row cell.
- Estimate: 1,500-2,500 cycles per moving ghost; 6,000-10,000 if all four move in one frame.
- Measured so far: the interrupt's median is about 960 cycles, but its worst case is 9,084
  (NORMAL) and 11,421 (FAST), of 14,915. An unconditional four-ghost redraw would overrun on
  the worst frames.
- ROM: 42 bytes free. Most of the about 550 bytes of `eyes_rotate2.asm` (shadow, composer, eye
  rotation, `$D4D6-$D6F9`) would no longer be needed.

## Proposed experiment: `bitmap-eyes` builds (MAME only, nothing for the cabinet yet)

Base: DX 1.2 stealth (dx-build-21 + font). Each step is a numbered build that Tighe can look at.

1. **Measure first (no ROM change).** Use the real cycle cost of a bitmap-eye update in a
   stand-alone routine run by Lua in a scratch copy. Then get the full distribution of
   interrupt lengths in NORMAL and FAST, not only median and maximum.
2. **Build 01: eyes in the bitmap, all four ghosts.**
   - Remove the eye sprites 9-12 and the sprite shadow. The game writes the table directly
     again, as the original does.
   - The directional bodies stay. Every body pattern a game can show holds the holed no-eyes
     body.
   - The returning eyes stay sprites: they have no body, so there is nothing to clash with.
   - New routine at the end of each video interrupt, for each ghost whose body has eyes:
     - if its position or direction changed, restore only the bits and colors it changed last
       time, and keep anything the game changed in between;
     - save what is under the new spot;
     - draw the white eye pixels and set those bytes' ink to white;
     - never recolor an energizer's byte.
   - Guards:
     - `$BF80`/`$BFB0` see and clear the pixel under any eye, not the eye;
     - all eyes are erased before `$9609` (at `$907D`, `$9104`), at screen changes (the `$9037`
       copy hook) and at game end;
     - a ghost's eyes are erased when it turns frightened or is eaten.
3. **Build 02 variants, only if build 01 overruns or looks wrong:**
   - **A:** update at most two ghosts per frame, in rotation. A ghost waiting its turn keeps its
     eyes in place for one frame.
   - **B:** hold the four bodies' Y/X one frame behind, so the body and its bitmap eyes always
     match.
     - Why: sprites change during blanking, while the bitmap is written mid-frame. Without B,
       some scanlines can show a body that has moved over its eyes' old spot for a frame.
4. **Checks (automatic, MAME):**
   - every frame, each ghost's bitmap eyes match its body's holes and direction;
   - once eyes have moved on, the bitmap is exactly maze + pellets, with no stray pixels;
   - pellets eaten, pellet count, score events and level ends are identical to a dx-build-21
     replay;
   - two-player pellet saves are identical;
   - no missed interrupts, and the full length distribution;
   - energizers blink as before;
   - attract mode is unchanged.
5. **Tighe's MAME look test**, then the CRT. Only the CRT can judge the 1.2 visible pixels per
   clashing byte and any one-frame tearing.

Known risks:
- **CPU time:** worst frames, FAST mode especially.
- **Clash:** pixels beside a passing ghost briefly turn white.
- **Interactions:** with the Pacscalator (`pacscalator_fix.asm`) and video-only mode.
- **ROM space:** if the routine plus guards do not fit in the freed space, the experiment needs a
  further cut. Any such cut would be named before building.

## Experiment, first round (2026-12-30)

Tighe: "yes start with you experiment, I'm also curious if we could do two ghost eyes as sprites
and two ghost eyes as backgrounds, making sure that the background eyes are done on the ghosts
that are vertically aligned with another sprite like a ghost, baby or a fruit." Also: "couldn't
we save the background under the ghost and then restore it"; "our eyes recolor bg could just
color in the eye area where there isn't a dot ... on the first stage the dots are yellow so
there might be some yellow showing through".

### Step 1: interrupt length, DX 1.2 stealth (dx-build-21), runtime observation

The full interrupt was measured, from the display step's status read to the handler's last
store, over about 27,000 game frames per run with the automatic player. FAST was forced by a
test-only RAM poke of `$62F3`.

| | median | p90 | p99 | p99.9 | max (of 14,915) |
|---|---:|---:|---:|---:|---:|
| NORMAL | 4,567 | 7,851 | 9,024 | 10,211 | 13,371 |
| FAST | 4,490 | 8,685 | 9,973 | 11,115 | 14,977 |

### ROM space: `maze-pack-build-04_2026-12-30_2237` (spec `maze_pack_02.json`)

- One-byte cell numbers per maze (`maze_pack2.asm`) instead of two-byte cell addresses.
  - All three mazes together have 257 different cells, so each maze keeps its own dictionary.
  - The dictionary address goes in RAM `$623C`.
- Each cell still takes 120 and 137 cycles. A maze draw is 75 cycles longer (prologue +15;
  +5 per pass-1 band).
- Free ROM: `$CD90-$DF8F`, 4,608 bytes; 998 more than before.
- MAME (`validate_maze_pack.py`): VRAM identical to the base in all 22 maze screens (3 mazes ×
  16 levels, closed and earned escapes).
  - The replay is not frame-identical (PIA, audio, game RAM): the extra 75 cycles shift later
    timing, as with maze-pack builds 01 and 02.
  - Sprite writes and NVRAM were identical.
- `dx-build-22_2026-12-30_2240` (spec `dx_15.json`) is DX 1.2 stealth rebuilt on it, with
  1,040 bytes free. Not validated further.

### `dx-build-23_2026-12-30_2247` (spec `dx_16.json`): hybrid eyes, first version, NOT WORKING

Sources:
- `eyes_bitmap_cfg.asm` sets BALL 0, BMAX 2.
- `eyes_hybrid.asm` is `eyes_rotate2.asm` without rotation, plus the selection:
  - an eyes sprite stays when at most three shown sprites in front of it meet its eyes lines;
  - otherwise the eyes go to the bitmap, up to two ghosts.
- `eyes_bitmap.asm`:
  - save, draw and put back;
  - Tighe's color rule;
  - guards on `$BF80`, `$BFB0`, `$907D` and `$9104`.
- `eyes_copy_06.asm`: forget the bitmap eyes at screen changes.

125 bytes of ROM free.

MAME checker, 30,000 frames each, NORMAL and FAST: **far too slow.**
- Bitmap eyes were wanted in 11-13% of frames: 1 ghost in about 2,000 frames, 2 ghosts in
  about 1,250 (NORMAL) or 1,940 (FAST).
- Longest interrupt: 36,926 (NORMAL) and 40,461 (FAST) cycles. 942 and 996 game frames were
  longer than a frame; 110 and 77 missed frame ticks.
- One moving bitmap ghost costs roughly 9,000 cycles: computing the masks, then putting back and
  drawing about 12 bytes each, with every byte addressed and recomputed separately.
- The checker's pixel, color and position counts are not trustworthy while the interrupt
  overruns: it samples while the eyes are half drawn. A run with in-budget code is needed
  before they mean anything.

### Next (proposal)

- Precompute each slot's list of (VRAM address, mask) once per new position.
- Put back and draw in one pass over the union of old and new bytes. A one-pixel move changes
  almost the same bytes.
- Target: under about 1,500 cycles per moving ghost, so two fit at p99.
- Then rerun the same checker. It should also sample right after the display step instead of
  at frame end.

## Experiment, second round: faster versions (2026-12-30/31)

Tighe: "yes go ahead with the faster version".

| Build (spec) | Change | Interrupt p99 / max, NORMAL | Frames over 14,915 (NORMAL / FAST, of about 27,000 / 28,800) | Checker |
|---|---|---|---|---|
| dx-build-23 (dx_16) | first version | not measured / 36,926 | 942 / 996 | not meaningful |
| dx-build-24 (dx_17, `eyes_bitmap2.asm`) | per-slot byte lists; at most one bitmap ghost drawn per frame, a waiting ghost's body held with its eyes | 15,566 / 20,911 | 431 / 750 | eyes drawn twice over themselves (see below) |
| dx-build-25 (dx_18, `eyes_bitmap3.asm`, `eyes_copy_07.asm`) | eyes put back, not forgotten, at table copies; shorter draw loop | 15,273 / 22,381 | 342 / 713 | energizer and overlap faults (see below) |
| dx-build-26 (dx_19, `eyes_bitmap4.asm`) | ink-only color restore; no bitmap eyes that could share pixels with another bitmap ghost's | 15,628 / 21,921 | 426 / 578 | NORMAL 1 pixel, 0 under-eye, 50 color; FAST 0, 0, 32 |

The interrupt was measured from the display step's status read to `$BBBC`. FAST was forced by
a test-only RAM poke.

Faults found and fixed (runtime observations with the checker):
- **dx-build-24:** a table copy can come without a screen redraw (for example at a life start).
  Forgetting the slots there let eyes be drawn over their own pixels, which were then saved as
  the background. Fix: put them back at every copy.
- **dx-build-25, energizers:** energizers blink by rewriting the color byte (`$1F`/`$11`) with the
  pixels set. Putting back a whole saved color byte undid a blink. Fix: change and put back the
  ink nibble only.
- **dx-build-25, overlap:** two bitmap ghosts whose eyes shared pixels left stale pixels.
  Fix: such a ghost keeps sprite eyes.

The checker (read-only Lua, sampled just after the display step):
- keeps a copy of the bitmap and color tables updated only by the game's own writes;
- compares every byte touched with that copy plus the drawn eyes;
- compares the saved pixels and inks;
- checks that each bitmap ghost's body is where its eyes are and its eyes sprite is hidden.

dx-build-26 (runtime observation):
- Bitmap eyes were in use in about 10% of game frames: 1 ghost in about 2,650, 2 ghosts in
  about 200.
- Lines lost by eyes sprites fell to 6,690 (NORMAL) in 26,838 game frames. For comparison,
  directional-eyes-build-16 lost 78,965 in 54,795 frames with the same automatic player,
  though the two plays differ.
- One remaining fault in NORMAL, unexplained: at frame 23,385 a draw changed a color byte but
  not its pixel byte (`$23D1`); the color differences that followed come from the same byte.
- ROM: 0 bytes free in `$CD90-$DF8F`. The pellet-test guards (51 bytes) are in `$BB28-$BB5E`,
  the unreachable rest of the original ghost pattern selector (no reference to it outside it;
  disassembly conclusion).

Time per interrupt (dx-build-26, NORMAL, 10,948 game frames):

| | median | p90 | p99 | max |
|---|---:|---:|---:|---:|
| choosing sprite or bitmap (BSEL to the table write) | 444 | 1,920 | 2,175 | 2,517 |
| bitmap eyes (BEYES) | 280 | 343 | 6,086 | 8,302 |
| whole interrupt | 5,029 | 9,782 | 15,479 | 21,921 |

Conclusion so far: the eyes now work in MAME except for one unexplained fault. But about 2% of
game frames still overrun, against about 1 frame in DX 1.2. Moving one set of bitmap eyes costs
up to about 6,000 cycles, and the crowding count about 2,000 when all ghosts show. Not ready for
Tighe's look test until that is fixed.

### dx-build-27 (dx_20, `eyes_bitmap5.asm`): Tighe's column check (2026-12-31), worse

Tighe: "if you take the maze and slice it into columns you just need to look in those columns
to see if there are multiple ghosts as your check. the fruit and column being a special case
because then if the fruit is lit and baby is in the same column as a ghost you would need
background eyes."

Implemented as counts of shown sprites per strip of 8 lines (26 strips at `$63A5`). An eyes
sprite stays if neither strip of its eyes lines holds four. Small pieces moved into unused
`$FF` fill (`$9FEA`, `$BFED`, `$E346`) to fit. MAME checker (runtime observation):

| | dx-build-26 (exact check) | dx-build-27 (strips) |
|---|---:|---:|
| interrupt median, NORMAL / FAST | 5,009 / 4,923 | 5,994 / 5,984 |
| frames over 14,915, NORMAL / FAST | 426 / 578 | 780 / 1,072 |
| frames with 2 bitmap ghosts, NORMAL / FAST | 177 / 217 | 1,573 / 1,279 |
| checker faults, NORMAL / FAST (pixel, color) | 1, 50 / 0, 32 | 1, 154 / 46, 127 |

- Clearing and filling the strips costs about 1,000 cycles on every frame. With at most 13
  sprites, comparing directly is cheaper.
- Strips are coarser than lines, so more ghosts went to the bitmap, and each costs a redraw.
- The lowest stack write seen was `$63BF`, the byte after the strips: no margin. Not safe as
  built.

The exact per-line check (dx-build-26) stays the base for further work.

## Ghidra decompile of TI-99/4A Pac-Man, and how its eyes are drawn (2026-12-31)

Tighe: "create a gyhidra script that does not use AI usage like we did with Baby Pac-Man to
decompile the ti-99 version to see code so we can figure out how Atari soft implemented there
background eyes code. also how many times a second does the ti-99 version update the screen is it
60 or 30?"

### Pipeline (`tools/analysis/decompile-ti99-pacman.sh`), deterministic, no AI

- Ghidra 12.0.4 has no TMS9900 processor.
  - `tools/ghidra/tms9900/make_tms9900_sleigh.py` generates one (446 SLEIGH constructors, from
    the TMS 9900 data manual's instruction formats).
  - The pipeline compiles it with Ghidra's `support/sleigh` into the project-local Ghidra
    settings (`.ghidra/config/...`). The Ghidra install is not changed.
  - Simplifications, stated in the generator:
    - registers are modeled as CPU registers, not as RAM at WP;
    - BLWP is shown as a call through its vector, RTWP as a return;
    - parity is not computed;
    - CRU instructions are p-code operations.
- `tools/analysis/ti99_seeds.py` reads the two banks from the `.rpk` and disassembles them with
  MAME's unidasm. It writes seeds:
  - the program entry and the jump tables;
  - calls followed by inline data, sized by the routine's `*R11+` reads before its first branch;
  - the far-call stub `BL @>6020` + target word, the bank swap;
  - returns, `B @>6036`.
- `SeedTI99.java` adds the console memory map, I/O labels, the inline data words and the
  entries. `FixTI99Flow.java` sets fall-throughs and returns, then reanalyzes. `ExportTI99.java`
  writes every function's C and the listing.
- `tools/analysis/check_ti99_listing.py` compares Ghidra's listing with unidasm, address by
  address.
  - Result: 2,266 instructions compared, **0 disagree**.
  - 6 are not comparable: unidasm's linear sweep decoded inline data there.
- Output (git-ignored): `artifacts/ghidra/ti99-pacman/`. Bank 0 has 26 functions and bank 1 has
  22, all decompiled.
- Limitation: routines that loop by pushing a continuation address and leaving through
  `B @>6036` (the drawing routine at `>7096`) decompile without their loop. Their listing is
  exact.

### The eyes (disassembly conclusion, matching the runtime trace above)

- `>7096`, entered from `>6856`, `>7058` and `>7552`, is a general bitmap drawing routine.
  - Its operands are R1 (position), R2 (a table of 16-pixel rows), R15 (mode).
  - Mode R15 low bits 0-1: 0 copy, 1 set (`SOC`), 2 flip (`XOR`), 3 clear (`SZC`); decoded at
    `>7176`-`>719E`.
  - Mode bit 3: also write R15's high byte as the color byte, `>2000` further in VRAM
    (`>71A6`-`>71C0`).
  - The high nibble of the low byte counts rows, decremented by `>10` at `>7154`. A row steps
    one line, or `>F8` more at a cell boundary (`>7160`-`>716C`). Each row is shifted by
    X & 7 across two byte columns.
- `>7028`-`>705C` draws a ghost's eyes:
  - `R15 = >F142`: flip (XOR), 4 rows, no color write; `>F146` when R9 = 2.
  - `R2 = >771E + 8 × R9`: four 4-row eye patterns, one per direction, matching the shapes found
    in the bitmap.
  - In some positions it uses `>7AE0` instead, all zero, which draws nothing. Which positions has
    not been worked out.
- So TI-99 Pac-Man needs no save buffer and changes no color. It flips the eye pattern into the
  bitmap, and flipping it again at the same place restores the background. The eyes show in the
  bitmap's existing ink.
- How often (runtime observation, level 1, about 49 s of play in MAME): the screen refreshes at
  60 Hz, but ghosts move only every 4-6 frames (about 11.4 times a second, 1-2 pixels a step)
  and Pac-Man every 4-5 frames (about 13 times a second, 2 pixels). The eyes are redrawn only
  when a ghost moves.

### What this suggests for DX (proposal)

Flipping (XOR) instead of saving and restoring would remove the save lists and roughly halve the
cost per byte. Costs:
- the eyes would take the corridor's ink (light yellow on maze 1), not white;
- pellet pixels under an eye show inverted while it is there;
- Baby's pellet test would still need its guard (a flipped pixel reads differently).

## XOR bitmap eyes (2026-12-31)

Tighe: "yes try the XOR method for the eyes".

`eyes_bitmap6.asm`, then `eyes_bitmap7.asm`:
- each slot keeps its list of bytes (address, mask); drawing and putting back flip the same list;
- no color changes; overlaps allowed (flips commute);
- the pellet test reads a pixel under an eye inverted back; clearing a pellet there sets the
  flipped pixel;
- the exact per-line selection is kept.

The MAME checker (read-only) keeps the true background, updated by every write except the flips
(game writes to an eye byte are stored flipped back). It requires every touched byte to equal
the background flipped by the eyes masks, and every color byte to be unchanged.

| Build (spec) | Moves per frame | Game frames | Pixel / color faults (NORMAL, FAST) | Frames over 14,915 (NORMAL, FAST) | Interrupt p99, NORMAL |
|---|---|---:|---|---|---:|
| dx-build-28 (dx_21) | 2 | about 28,800 | 0, 0 / 0, 0 | 472, 557 | 16,943 |
| dx-build-29 (dx_22) | 1 | about 27,000 | 301, 0 / 0, 0 | 136, 323 | 14,385 |
| dx-build-30_2026-12-31_0220 (dx_23) | 1 | 36,836 / 36,845 | 0, 0 / 0, 0 | 219, 575 | 14,498 (FAST 15,506) |

- dx-build-29's stray pixels came from a race. `eyes_copy_07.asm` puts the eyes back before the
  copy masks IRQ, so the display step could interrupt a put-back halfway on the same slots.
  Version 7's BEALL masks IRQ itself. This is probably also version 4's one unexplained fault.
- With one move per frame, a second bitmap ghost waits a frame, its body held with its eyes.
- RAM: slots `$62FB-$6364`. The lowest stack write seen (dx-build-28, 8,000 frames) was
  `$63C1`; the power-on RAM test also writes there.
- ROM: about 120 bytes free.
- For comparison, DX 1.2 stealth (dx-build-21) overran on about 1 game frame in 27,000.

Not done: Tighe's look test in MAME; any cabinet test.
