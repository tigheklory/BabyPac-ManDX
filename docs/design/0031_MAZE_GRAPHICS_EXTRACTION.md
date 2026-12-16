# Prompt 0031 — Maze graphics extraction

Prompt ID: `BABY-PAC-MAN-DX-TIGHE-USE-ONLY-INCREMENTAL-NO-REUSED-UNIQUE-PROMT-ID-0031`
Date: 2026-12-16 (America/New_York). Supersedes the unexecuted Prompt 0029.

## Result

- All three Baby Pac-Man mazes are decoded from the ROM and match MAME exactly, in video
  memory and on screen, for all 16 levels.
- Tighe has three complete mazes to edit as ordinary 192×224 pictures.
- Pac-Man's maze and Ms. Pac-Man's four mazes, in six color schemes, are exported as references.
- **No tile is shared on screen.** The game uses a full bitmap, so any spot can be changed
  without affecting another.
- **Artwork can affect pellets.** Movement ignores the picture, but the pellet test reads it.

No ROM, gameplay or existing artwork was changed. Images stay in ignored local storage.

## Files

Under `artifacts/graphics/0031-maze-artwork/`:

| Path | Contents |
|---|---|
| `working-artwork/maze-1_EDIT.png`, `maze-2_EDIT.png`, `maze-3_EDIT.png` | **The files to edit:** walls, ghost house and escape routes on black |
| `working-artwork/maze-N_EDIT_layers.ora` | The same maze with pellet, energizer, keep-clear and navigation layers |
| `working-artwork/guides/` | Those guide layers as separate transparent PNGs |
| `baby-pac-man/complete-mazes/maze-N/` | Original layers, complete images and manifest; `reference/` has labeled 8× sheets and overlays |
| `baby-pac-man/original-tiles/`, `monochrome-masks/`, `color-previews/` | 322 wall tiles, 105 pellet tiles, the energizer, and all 16 level color schemes |
| `pac-man/`, `ms-pac-man/` | Reference tiles, complete mazes and layers, 224×248 |
| `tile-sheets/` | Tile atlases, `tms9928a_palette.gpl`, color swatches and color-rule examples |

Working files are created once. Later runs never change them.

The `.ora` files are in OpenRaster, a layered format GIMP can open. They passed structural
checks, but GIMP is not available to this tool, so opening them is untested. The PNGs are the
fallback. No XCF was made, because no existing tool here can write one reliably.

## How the original draws a maze

### Video mode

**Runtime observation, identical on all 16 levels:** registers `02 C2 06 7F 07 36 07 01`.

| Table | VRAM | Use |
|---|---|---|
| Colors | `$0000-$17FF` | One byte per 8-pixel native row: ink and background color |
| Names | `$1800-$1AFF` | Always 0-255 three times, so each cell owns its pattern |
| Sprite attributes | `$1B00-$1B7F` | Not part of the maze |
| Patterns | `$2000-$37FF` | The picture, one bit per pixel |
| Sprite patterns | `$3800-$3FFF` | Not part of the maze |

This is Graphics II mode used as a bitmap. The maze fills 24×28 cells. The four cell rows above
it hold the score.

Native pixel (x, y) appears on the portrait monitor at (191 − y, x). In the maze images,
x = image row + 32 and y = 191 − image column.

### ROM data

Pointers start at `$8028`, with one entry per maze.

| Data | Maze 1 | Maze 2 | Maze 3 | Format |
|---|---|---|---|---|
| Wall bitmap | `$CA90` | `$D510` | `$C010` | 2,688 bytes: the right half of the portrait maze |
| Color slots | `$E420` | `$E4C8` | `$E378` | 168 bytes: one of four slots per 4×8 portrait block |
| Pellet positions | `$E65E` | `$E756` | `$E570` | Coordinate pairs; each also draws its mirror twin |
| Pellet count | 240 | 244 | 230 | One byte |
| Corridor records | `$EBB8` | `$EF1E` | `$E852` | Ten bytes each |
| Side tunnel bars | `$97C0` | `$97C5` | `$97BA` | Short byte lists |

The left half is always the mirrored right half. The table `$9664` gives four color bytes per
level.

### Order of drawing

| Step | Routine |
|---|---|
| Color slots | `$92F8-$9358` |
| Wall bitmap, then its mirror | `$9368-$93C4` |
| Open escape routes, if earned | `$97CA-$9801` |
| Side tunnel bars, if the tunnel is closed | `$9786-$97B8` |
| Pellets | `$9505-$95C0` |
| Energizers | `$BEC2-$BF17`, in color only |
| Lives icons | `$8929-$8952` |

### Levels and colors

Mazes 1, 2 and 3 repeat in that order. Slot 0 is the pellet color, always white. Slot 1 is
mostly the outer wall, ghost house and escape routes; slots 2 and 3 are the inner walls.

| Level | Maze | Slot 1 | Slot 2 | Slot 3 |
|---:|---:|---|---|---|
| 1 | 1 | light red | light green | light green |
| 2 | 2 | light green | cyan | cyan |
| 3 | 3 | cyan | light red | light red |
| 4 | 1 | medium red | light green | cyan |
| 5 | 2 | medium green | cyan | light blue |
| 6 | 3 | cyan | light yellow | light green |
| 7 | 1 | light red | black | light green |
| 8 | 2 | light green | black | cyan |
| 9 | 3 | cyan | black | light red |
| 10 | 1 | medium red | black | black |
| 11 | 2 | medium green | black | black |
| 12 | 3 | cyan | black | black |
| 13 | 1 | cyan | light green | light green |
| 14 | 2 | medium red | cyan | light green |
| 15 | 3 | light red | light green | black |
| 16 | 1 | magenta | black | black |

Black slots are original: some later levels have invisible inner walls. The game's level number
stops at 16 and then returns to 13 (`$92A0-$92AA`).

In maze 2, one pellet has two pixels in a wall color. This is original and is kept.

## Picture versus movement

**Disassembly conclusion, confirmed at runtime:**

- Player and ghost movement uses only the corridor records. Changing walls cannot move or
  open a corridor, and a drawn wall cannot block one.
- 29,274 recorded player and ghost positions lay on the decoded corridors, with none off them.
  Ghosts in the pen and characters on escape routes use separate handling and were left out.
- The player's pellet test (`$BF80`, called from `$AA15`) reads the pattern bit at the corridor
  center. **Any ink pixel there counts as a pellet.** It would be erased, scored and subtracted
  from the remaining count, which could end the level early.
- `$9609` also reads pellet pixels back from the screen to remember them.

Energizers and fruit use fixed coordinates. Original walls never touch a corridor center, which
a test confirms.

## Artist's guide to the hardware

### Colors

Fifteen fixed colors are available: `tile-sheets/tms9928a_palette.gpl`. RGB values are MAME's
approximation, so the CRT will look different.

**The rule:** divide the picture into strips 1 pixel wide and 8 pixels tall, starting at rows
0, 8, 16 and so on. Each strip can hold two colors. Neighboring strips are independent.

On a normal TMS9928A screen the strips are horizontal. The rotated monitor makes them vertical,
so colors can change freely from left to right but only two fit within 8 pixels vertically.
`tile-sheets/color-rule_examples.png` shows this on real maze tiles.

| Example | Fits? |
|---|---|
| Blue outline on black, any shape | Yes |
| Vertical wall with a blue, cyan and white cross-section | Yes: each column is its own strip |
| Horizontal wall with blue, then cyan, then black within one 8-row group | No: three colors |
| The same wall with the color change on a multiple of 8 rows | Yes |
| Colored outline next to a pellet in the same strip | No: the strip already has white and black |

### Hardware versus current game code

| | Hardware allows | Current drawing code allows |
|---|---|---|
| Shapes | Any pixel | Any pixel, but the left half mirrors the right |
| Wall color | Two per 1×8 strip | One per 4×8 block, plus black |
| Wall colors per level | 15 | Three slots, plus the pellet slot |
| Background | Any color | Black in every level table |
| Unique tiles | All 672 maze cells | All 672, from a mirrored half |

**Artwork within the right-hand column can use the existing drawing code by replacing data.**
Anything beyond it needs a new drawing routine and more ROM space, which is a separate assignment.

### Areas the game draws over

| Area | What happens |
|---|---|
| Corridor centers (magenta in the keep-clear guide) | Must not hold ink; pellets go here |
| Pellet strips | White on black |
| Energizer cells | Forced to white and black, and hidden until earned |
| Escape doors: 8×12 pixels at columns 44-55 and 136-147; rows 184-191 in maze 1, 200-207 in mazes 2 and 3 | Erased when an escape route opens |
| Side tunnel bars, columns 21-22 and 169-170 | Drawn over when the tunnel is closed |
| Bottom row, columns 72-119, rows 216-223 | Covered by the lives icons |

## Space and deduplication

- Pattern and color tables are 6,144 bytes each and cover the whole screen. One maze uses 672
  of 768 cells, so video memory does not limit unique tiles.
- The original stores 8,064 bytes of wall bitmaps. The three stored halves contain 199 different
  tiles, so a tile-and-map form would need about 2,600 bytes.
- Three full mazes with a free color byte for every strip would need 32,256 bytes
  uncompressed, nearly the whole 32 KB program. They would need deduplication or compression.
- Unique original tiles per full maze: 149, 162 and 178, excluding the empty tile.

## Manifests

Each `maze-N_manifest.json` lists all 672 cells with tile ID, pattern and color bytes, VRAM and
ROM addresses, color slots, mirroring and dynamic uses, plus pellets, doors, bars, corridor
records and routines. `baby-pac-man/tiles_manifest.json` lists every place each tile is used.
Tile IDs are offline labels; the original game has no tile numbers. Both stay local because they
contain original data. `specs/graphics/0031_mazes.json` holds the committed settings.

## Validation

| Check | Result |
|---|---|
| 16 levels, plus closed and earned states for each maze: 22 captures of 10,656 VRAM bytes | No differences |
| About 41,000 screen pixels per capture, outside sprites and lives icons | No differences |
| Pac-Man and six Ms. Pac-Man mazes, 54,224 pixels each | No differences |
| Every pellet lies on a corridor | 240, 244 and 230 |
| Manifest ROM addresses | Every cell checked by a test |

Later levels were reached by setting emulator memory. Pac-Man and Ms. Pac-Man walls are decoded
from their graphics ROMs; the tile maps were read from the running games.

```sh
make maze-graphics-0031     # regenerate references; never changes working-artwork
make mame-validate-0031
```

## Limits for a future importer

- It must force keep-clear pixels to background and reject strips with more than two colors.
- It must choose which color of a strip is ink. A colored floor is possible only if the floor is
  the background color.
- Artwork shows one color scheme. Sixteen level schemes, including the invisible walls, need a
  decision before import.
- Asymmetric mazes or more colors need a new renderer.
- The space needed depends on the finished art, and free ROM space has not been established.
- Between-screen wipe effects (`$96A4-$9784`) draw over the maze briefly. They were not extracted.
- The cabinet CRT has not been tested.
- The MPU message-order difference from Prompt 0030 remains an open cabinet check. It was not
  studied here.
