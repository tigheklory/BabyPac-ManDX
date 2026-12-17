# Maze artwork builds 01 and 02

Date: 2026-12-16 (America/New_York). Follow-up to Prompt 0031, requested by Tighe. No new prompt ID.

Tighe's maze 1 walls, on top of `frightened-ghosts-build-02`. Mazes 2 and 3 are still original.

## What changes

Every change replaces existing data in place. No code moves and no free ROM space is used.

| Address | Bytes | Data |
|---|---:|---|
| `$CA90-$D50F` | 2,688 | Maze 1 wall bitmap (right half; the game mirrors it) |
| `$E420-$E4C7` | 168 | Maze 1 color slots |
| `$9664`, then every 12 bytes to `$96A0` | 4 each | Color bytes for levels 1, 4, 7, 10, 13 and 16 |
| `$97C2-$97C3` | 2 | Side tunnel bars for maze 1 (`FF FE` to `FF FC`) |
| `$8000`, `$C000`, `$E000` | 1 each | U9, U11 and U12 checksum bytes |

Corridors, pellets, movement, code and the MPU and sound ROMs are untouched.

## Import rules

- Slot 1 is outer wall, ghost house and escape lanes; slot 2 is inner wall; slot 3 is doors.
- Art colors snap to the hardware palette: blue `$4`, pink `$9`. Pixels under half opacity are dropped.
- Energizer shapes are stored inside the wall bitmap, so those bytes stay original.
- The bar routine overwrites whole bytes. Each bar byte therefore includes the wall it crosses.
- The builder refuses uneven halves, two colors in a 4x8 block, and ink in corridor centers,
  energizer cells or the lives area.

## Differences from the drawing or the original

- **Side tunnel bars are blue, not pink.** The bottom 8 rows of each bar share hardware color
  strips with the blue wall, so pink would also recolor that wall. A pink bar needs new code or moved art.
- **Build 01 only:** pink doors in slot 3. Level 7 showed every inner wall; levels 10 and 16 hid them.
- All maze 1 levels use the same blue. The original changes colors between them.

## Build 02: original hidden walls kept

Tighe had not seen levels 7, 10 and 16, and asked to preserve their behavior and make the doors
light yellow.

- **Every inner wall in Tighe's drawing lies entirely inside one of the original's two inner
  color areas** (slots 2 and 3). Each keeps its original slot, so each level hides what the
  original hides: some inner walls on level 7, all on levels 10 and 16. Outer walls never hide.
- Doors moved to slot 0, the dot color, to free slot 3. Maze 1 dots and doors are light yellow
  (`$B`). Mazes 2 and 3 keep white dots.
- Energizers stay white on every maze. Their color is the immediate `$1F` at `$BEE5`, shared by all mazes.
- Pac-Man's dots and energizers are peach (255, 184, 174) in the `puckman` reference, not yellow.
  Light yellow is the nearest TMS9928A color.
- Build 02 combined SHA-256 `978c3096ce572fd9b99f6eb2b43b4a4b4862363d16406973fc7314c37cbf9497`;
  MAME archive `4fd219f2e45308c20e47d76e0636c2f02c2eacb9134c88dfa5bb5ce63c8a3cf5`.
  It passed the same MAME checks as build 01, with dots, doors and hidden walls compared on every level.

`specs/graphics/maze_artwork.json` holds the colors.

## Validation in MAME

| Check | Result |
|---|---|
| Levels 1, 4, 7, 10, 13, 16, plus closed and earned states of level 1, against Tighe's drawing | No differences |
| Mazes 2 and 3 on their ten levels, plus closed and earned states: video memory against the base build | No differences |
| Replayed 17,000-frame game: game RAM, sprites, color writes, PIA writes, audio, NVRAM | Identical to the base build |

Stack bytes between `$63EA` and `$63FD` differ in some samples, because they briefly hold the bytes
being drawn. Levels were set in emulator RAM. The lives icons were left out of the screen check.

Not done: Tighe's manual test and any cabinet test. The Prompt 0030 message-order question stays open.

Combined image SHA-256 `14bb591cfd995149617143f0cabe43924626beafa59bb742f3bc28d160a22d59`.
MAME archive SHA-256 `14f949b364b1c161c89b1d337e5e323d78b721e17dad1c1c3bcead2e79aa9a6c`.

```sh
make maze-artwork-rom            # unchanged art reuses its build; changed art gets a new number
make mame-validate-maze-artwork
```

## Build 03: Tighe's maze 2 in Ms. Pac-Man-like colors (2026-12-17)

`maze-artwork-build-03_2026-12-17_1437`, from `specs/graphics/maze_artwork_03.json`
(`make maze-2-rom`). Maze 1 is the same as build 02. The ghost AI on top of it is
`namco-ai-build-03_2026-12-17_1438` (`make namco-maze-2-rom`).

**What Tighe asked for:**
- Maze 2 should look like Ms. Pac-Man's first maze: a peach maze with white dots.
- Cyan becomes peach (dark yellow), and green becomes a red, choosing the red closest to
  Ms. Pac-Man.
- Maze 1 dots stay light yellow, as in build 02.

**Ms. Pac-Man's maze 1** (verified ROM data: `mspacman.zip` color PROM `82s123.7f`, 0031 export):

| Part | Ms. Pac-Man RGB | Used here |
|---|---|---|
| Wall fill | (255, 184, 174) | dark yellow `$A`, Tighe's choice (light yellow `$B` is nearer) |
| Wall outline | (255, 0, 0) | medium red `$8`, the nearest (dark red `$6` is a close second) |
| Dots | (222, 222, 255) | white `$F`, the nearest |

**The colors:**
- Tighe's light green (outer walls, slot 1) becomes medium red, and his cyan (inner walls,
  original slots 2 and 3) becomes dark yellow.
- Every maze 2 level (2, 5, 8, 11, 14) uses these colors.
- Inner slots that the original leaves black (levels 8 and 11) stay black, so the same walls
  hide.
- Energizers stay white (`$BEE5` is shared).

**Only Tighe's changes are tracked.** He edited the original maze rather than redrawing it:
- 11,374 of his 14,004 wall pixels are the original Bally walls. He added 2,630 and removed 144.
- `artwork/mazes/maze-2/maze-2_tighe.ora` therefore holds only "Tighe's added walls" and
  "Tighe's removed walls".
- The builder draws the original walls and the side tunnel bars, which he left unchanged,
  from the ROM, then applies his changes.
- The result equals his working layer for all 14,004 pixels, colors included.

**Bytes changed from build 02:** the maze 2 wall bitmap and color slots, one side-tunnel-bar
byte that now carries his wall, the five maze 2 level color rows, and the checksum bytes.

**Validation in MAME:**
- **Every level** matched its expected screen: levels 1, 2, 4, 5, 7, 8, 10, 11, 13, 14 and 16
  against the artwork (plus closed and earned states of levels 1 and 2), and maze 3 against the
  base build.
- **Replayed 17,000-frame game:** identical to the base build, apart from the usual stack bytes.
- **The first run reported 4 pixels on each maze 2 level.** They are the original maze 2 dot
  with two pixels in an inner wall slot (0031). They are now dark yellow, as the hardware draws
  them, so the validator now expects their area's color.

`namco-ai-build-03` nine-game MAME validation: 1,167 decisions match the reference, no mismatches, no
missed interrupts, longest interrupt 9,205 of 14,915 cycles.

**Known visual issue:** Baby Pac-Man and Sly are dark yellow `$A`, the same as the new inner
walls.

Tighe's manual test and a cabinet test are still to do.

## Build 04: Tighe's maze 3 in the original colors (2026-12-17)

`maze-artwork-build-04_2026-12-17_1525`, from `specs/graphics/maze_artwork_04.json`
(`make maze-3-rom`). Mazes 1 and 2 are the same as build 03. The ghost AI on top of it is
`namco-ai-build-04_2026-12-17_1525` (`make namco-maze-3-rom`).

**Colors:** Tighe liked the current colors, so every maze 3 level (3, 6, 9, 12, 15) keeps its
original level color table, including black inner slots. His cyan marks outer walls and his
light red inner walls, as on level 3.

**Only his changes are tracked.**
- 8,541 of his 10,916 wall-layer pixels are the original walls, so as with maze 2 only his
  added pixels and a removed-pixel mask are tracked.
- His wall layer also held the dots and energizers in white. They matched the ROM's 1,128 dot and
  energizer pixels exactly, so the importer dropped them; the game draws its own.
- The side tunnel bars are unchanged and come from the ROM.

**Two things the hardware cannot draw as drawn.** Tighe chose a fix for each on 2026-12-17:

| Problem | Fix |
|---|---|
| The diagonal hatching leans the same way on both sides. The hardware stores the right half and mirrors it. | The right half is used. The left side shows the stripes mirrored, and walls that cross the center show a chevron. |
| A closed side tunnel bar writes one byte to both rows of its column. Art pixel (170, 92) was wall and (169, 92) was not. | (170, 92) is removed, and the mirror removes (21, 92). |

Both fixes are recorded in the spec (`mirror_right_half`, `approved_removals`). The tracked
artwork is exactly as he drew it.

**Bytes changed from build 03:** the maze 3 wall bitmap and color slots, one side-tunnel-bar
byte, and the checksum bytes. No level colors changed.

**Validation in MAME:**
- **Every level:** all 16 levels, plus the closed and earned states of levels 1-3, match the
  artwork with no differences.
- **Replayed game:** identical to the base build.
- **`namco-ai-build-04`:** 1,167 decisions match the reference, with no mismatches and no missed
  interrupts.

Tighe's manual test and a cabinet test are still to do.
