# Packed maze walls (2026-12-18)

Tighe chose this on 2026-12-18 to free ROM space for directional ghost eyes
(`docs/design/DIRECTIONAL_GHOST_EYES.md`). It is follow-up work with no prompt ID.

## Result

`maze-pack-build-03_2026-12-18_1134` is `namco-ai-build-04` with the three maze wall bitmaps
packed.

- **ROM:** 3,610 contiguous bytes are now free, at `$D176-$DF8F` in U11.
- **Screens and play:** identical in MAME (see the validation below).
- **Testing:** not yet played by Tighe; no cabinet test.

| Build | Image SHA-256 | MAME archive SHA-256 | Status |
|---|---|---|---|
| `maze-pack-build-01_2026-12-18_1127` | `4b7037d4…` | `c9528297…` | Superseded: 2,776 cycles faster than the original, so the replay diverged |
| `maze-pack-build-02_2026-12-18_1130` | `962f9826…` | `cfc2c32b…` | Superseded: same total time, but IRQ mask windows differed; 37 MPU writes landed one frame later |
| `maze-pack-build-03_2026-12-18_1134` | `57a09bbf…` | `9d86d581…` | **Current:** cycle-exact, everything identical |

## What changed

**Original format** (disassembly conclusion, `$9368-$93C7`):
- Each maze's walls are 12 bands × 28 cells × 8 bytes (2,688 bytes).
- Pass 1 copies them to VRAM `$2020 + band × $100`.
- Pass 2 draws the mirror half at `$2C20 + band × $100`, taking the bands in reverse order and
  each cell's bytes backwards.
- The maze table at `$8028` holds the bitmap pointers at offset 6 (`$802E`, `$8030`, `$8032`).
  Only the two draw passes read them.

**New format:**

| Maze | Unique 8-byte cells | Packed size (was 2,688) |
|---|---:|---:|
| 1 | 87 | 1,368 |
| 2 | 84 | 1,344 |
| 3 | 112 | 1,568 |

- Each maze is a map of 336 two-byte cell addresses followed by its dictionary of unique cells.
- The routine (`specs/graphics/maze_pack.asm`, 174 bytes) sits at the start of the old bitmap
  area, `$C010`.
- `$9368` is now `LBRA` to it; the rest of the old routine is `$FF`.

**Timing is cycle-for-cycle the original's:**
- the same 87,489 cycles;
- the same stack contents during the draw;
- the same instructions around each band;
- IRQ masked for exactly 3,376 cycles per pass-1 band and 3,859 per pass-2 band, at the same
  moments;
- each cell padded to 120 or 137 cycles.

The two-byte cell addresses make this possible. Builds 01 and 02 showed that both the total
time and the mask windows matter for an identical replay.

## Checks

**Before building** (`tools/graphics/pack_mazes.py`):
- The base is recomputed from tracked sources and checked by hash.
- The draw code must be the expected original bytes.
- The three bitmaps must fill the region exactly.
- A model of the new routine, reading the final ROM bytes, must make the same VRAM writes in
  the same order as the original for every maze.

**In MAME** (`make mame-validate-maze-pack`, runtime observations):
- **Video memory:** all 16 levels, plus closed and earned states on levels 1-3, were dumped
  while the maze was shown. All 22 of 22 complete 16 KiB dumps are byte-identical to
  `namco-ai-build-04`.
- **Recorded 17,000-frame 0026 game:** identical to build 04 in sprite and color writes, every
  pinball-board PIA write, sound (WAV), game RAM `$6000-$637F` and NVRAM. Only 9 stack bytes
  at `$63F2-$63FC` differ; they are scratch values that are not read later.
- **Draw time measured in MAME:** 92,215 cycles including interrupts, the same as build 04.

**Unit tests:** `tests/test_maze_pack.py`.

## Effect on maze editing

Tighe's maze workflow is unchanged.
- Maze artwork builds still write the original bitmap format.
- The AI build sits on top.
- `make maze-pack-rom` packs whatever the base holds.
- New maze art means a new base build, then repacking.
- `specs/graphics/maze_pack_01.json` names its base by hash, so it refuses an unexpected base.
