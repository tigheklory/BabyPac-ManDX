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
