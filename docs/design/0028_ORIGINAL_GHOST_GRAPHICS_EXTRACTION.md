# Prompt 0028 — Original ghost graphics extraction

Prompt ID: `BABY-PAC-MAN-DX-TIGHE-USE-ONLY-INCREMENTAL-NO-REUSED-UNIQUE-PROMT-ID-0028`
Date: 2026-12-16 (America/New_York). Supersedes Prompt 0027.

## Result

| Game | Status |
|---|---|
| Baby Pac-Man, set 1 | Complete: all 7 ghost patterns, 36 color previews |
| Pac-Man | **Not extracted.** Two graphics ROMs are missing; the exporter is ready for them |

Baby Pac-Man's ghosts use very little art: two body frames, one eyes frame and four
score frames. There are **no directional bodies or eyes** and **no separate frightened
art**. Those absences are facts about the ROM, not gaps in the extraction.

No ROM, gameplay, rendering or AI was changed. The images are copyrighted, so they stay in
ignored local storage and are not shown here.

## Files for GIMP

Under `artifacts/graphics/0028-ghost-artwork/`:

| Directory | Contents |
|---|---|
| `baby-pac-man/original-frames/` | The 7 patterns, white on transparent, RGBA |
| `baby-pac-man/monochrome-masks/` | The same 7 patterns as 1-bit black and white PNGs |
| `baby-pac-man/color-previews/stock/` | 19 frames in original colors |
| `baby-pac-man/color-previews/prompt-0026/` | 17 frames in the 0026 colors |
| `pac-man/` | `MISSING_ROMS.txt` until the ROMs are supplied |
| `sprite-sheets/` | Each sheet at native size without labels, and at 8× with labels and pixel grid |
| `working-artwork/` | Empty, for Tighe. The exporter never writes here |

Every frame is 16×16, upright as on the installed portrait monitor, with its transparent
margins intact. Keep that canvas size: cropping would shift the sprite in the game.

No XCF files were made, because GIMP was not found on the Linux command path and nothing
was installed.

## Baby Pac-Man

### Source

| Item | Value |
|---|---|
| ROM | `891-06-u12.764` (U12) in `roms/babypac.zip` |
| SHA-256 | recorded in `specs/graphics/0028_baby_pac_man_ghosts.json` and checked on every run |
| Sprite patterns | `$F4C2-$FCC1`, 2,048 bytes, 64 patterns of 16×16 one-bit pixels |
| Video memory | Copied unchanged to VRAM `$3800-$3FFF` by `$80F0` at power-up and `$9037` before screens |

All 64 patterns were viewed, and the ghost patterns were confirmed from the code that writes them.

### Frame inventory

| Pattern | ROM | VRAM | Use |
|---|---|---|---|
| `$54` | `$F762` | `$3AA0` | Body, frame 1 |
| `$58` | `$F782` | `$3AC0` | Body, frame 2 |
| `$5C` | `$F7A2` | `$3AE0` | Returning eyes: two rings, no pupils, same for every direction |
| `$64` | `$F7E2` | `$3B20` | Score 2000, first ghost caught |
| `$6C` | `$F822` | `$3B60` | Score 4000, second |
| `$78` | `$F882` | `$3BC0` | Score 8000, third |
| `$80` | `$F8C2` | `$3C00` | Score 16K, fourth |

- All four ghosts share every pattern. Their pattern bytes are at VRAM `$1B02`, `$1B06`,
  `$1B0A` and `$1B0E`.
- `$BB25-$BB5C` alternates the two bodies every 4 game ticks, in normal, frightened and
  flashing states alike. Only the feet differ.
- The body's eyes are holes showing the background, not separate art. The `$5C` eyes are a
  different, larger shape and do not fit the holes.
- A caught ghost's sprite becomes its score, then the eyes. `$BC87` picks the score.
- The fruit score table at `$85D2` uses other patterns, so ghost scores are not shared with it.

### Stored, composed and palette-only

- **Stored:** the 7 patterns above, listed once each in the manifest.
- **Composed at runtime:** none. Each ghost is one hardware sprite.
- **Palette only:** the four ghost colors, frightened (`$04`) and flashing (`$0E`/`$04`).
  The previews show these, but they contain no additional art.

### Colors

| Ghost | Stock | Prompt 0026 |
|---|---|---|
| Binky | `$06` | `$08` |
| Sly | `$0C` at maze start, `$02` later | `$0A` |
| Pippy | `$0D` | `$0D` |
| Dinky | `$07` | `$07` |
| Frightened / flash / eyes and scores | `$04` / `$0E` / `$0F` | same |

RGB values are MAME 0.276's approximation of the TMS9928A. A CRT will look different.

### Orientation

The monitor is mounted rotated, so each native image is turned 90° clockwise. To convert
finished art back to sprite bytes, turn it 90° counter-clockwise first. The hardware X/Y
position is the native top-left pixel, which is the **top-right** pixel of the exported image.

### Checks

- Every exported image converts back to its exact 32 ROM bytes.
- `make mame-validate-0028` replays the recorded 0026 game on the stock and 0026 ROMs and
  compares the exports with MAME's screen pixels.
- 3,531 ghost samples per ROM were compared, and 3,527 matched in every ghost pixel. The four mismatches
  are in one level-change frame, where the sprites were set but none was drawn yet.
- The ghost slots never showed an undeclared pattern or color. Sprite 0 is also borrowed for
  Baby Pac-Man himself (pattern `$0C`) between screens; that is declared and is not a ghost.
- The VRAM pattern table equaled the ROM in all 33 checks during the game.
- Three minutes of attract mode showed no ghosts, as sprites or in the background.

Not seen on screen: scores 8000 and 16K. The 8000 pattern was recorded in video memory
during the same game but not in a sampled picture. The 16K score is supported by the code only.

## Pac-Man

### ROMs Tighe needs to supply

| File | Contents | SHA-1 | Same data in the Namco `puckman` set |
|---|---|---|---|
| `pacman.5f` | Sprites: all playing ghosts | `4a937ac02216ea8c96477d4a15522070507fb599` | `pm1_chg3.5f` + `pm1_chg4.5j` |
| `pacman.5e` | Tiles: introduction ghosts, snagged cloak | `06ef227747a440831c9a3a613b76693d52a2f0a9` | `pm1_chg1.5e` + `pm1_chg2.5h` |

Put them in any ZIP in `roms/`, then run `make ghost-graphics-0028`. Files are recognized by
hash, so their names do not matter. Do not replace the existing archives.

What is already present:

- `roms/pacman.zip` has only the four program ROMs, all verified.
- The color PROMs `82s123.7f` and `82s126.4a` are missing there, but `roms/mspacman.zip`
  contains both, with the exact hashes MAME lists for Pac-Man.
- Ms. Pac-Man's own `5e` and `5f` have different hashes and were **not** used as substitutes.

### Frames that will be exported

Found by running the verified program ROMs with blank graphics in a temporary directory, with
memory changes in the emulator to reach the intermissions:

| Frames | Sprite or tile | Color set |
|---|---|---|
| Body: right, down, left, up; 2 frames each | `$20-$27` | `$01`, `$03`, `$05`, `$07` for the four ghosts |
| Returning eyes, every direction | the same `$20-$27` | `$19`, which hides the body |
| Frightened, 2 frames | `$1C-$1D` | `$11`; flashing `$12` |
| Scores 200, 400, 800, 1600 | `$28-$2B` | `$18` |
| Intermission 2, torn cloak, 2 frames | `$32-$33` | `$1D` |
| Intermission 3, first pass, 2 frames | `$08-$09` | `$01` |
| Intermission 3, second pass, two sprites side by side, 2 frames | `$0C-$0D` and `$0A-$0B` | `$01` and `$1E` |
| Introduction-screen ghost, 16×24 | tiles `$B0-$B5` | `$01`, `$03`, `$05`, `$07` |
| Intermission 2, snag in 5 stages | tiles `$60-$6D` | `$01` |

- The body art contains the eyes as separate pixel values, so the eyes are a palette-only
  variation. The tile frames are composed at runtime from 8×8 tiles.
- The codes are runtime observations. What the intermission frames show has not been
  confirmed by eye, because their graphics are missing.
- The introduction nickname text and intermission Pac-Man sprites are not ghost art.

### Decoder check

The decoder was tested in temporary storage on the complete Ms. Pac-Man set. Against MAME,
97.8% of 71,680 screen tiles matched exactly; sprites covering tiles were not excluded.
Ghost sprites matched exactly for bodies in all four directions, frightened, eyes and scores.
No Ms. Pac-Man image was delivered. Pac-Man's own frames still need to be reviewed once extracted.

## Manifest and tools

| File | Purpose |
|---|---|
| `baby-pac-man/manifest.json` (local) | Per frame: ROM address, VRAM and pattern index, consumers, state, colors, hashes |
| `specs/graphics/0028_baby_pac_man_ghosts.json` | Reviewed source data for that manifest |
| `specs/graphics/0028_pac_man_ghosts.json` | Pac-Man frame list and required ROM hashes; its manifest is written on extraction |
| `tools/graphics/extract_ghost_graphics.py` | Exporter; stops rather than replace a file that differs |
| `tools/mame/bpdx0028_ghost_frames.lua`, `tools/mame/validate_0028.py` | Screen comparison |
| `tests/test_ghost_graphics.py` | Decoder, round-trip and protection tests |

Baby Pac-Man's one-color sprite limit is a property of the original art only. It is not a
limit on the new artwork; displaying multicolor art is a separate assignment.
