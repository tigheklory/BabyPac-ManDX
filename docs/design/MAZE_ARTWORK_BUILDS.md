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
