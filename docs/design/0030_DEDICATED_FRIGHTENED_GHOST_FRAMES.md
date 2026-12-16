# Prompt 0030 — Dedicated frightened ghost frames

Prompt ID: `BABY-PAC-MAN-DX-TIGHE-USE-ONLY-INCREMENTAL-NO-REUSED-UNIQUE-PROMT-ID-0030`
Date: 2026-12-16 (America/New_York)

## Result

Frightened and flashing ghosts now have their own two 16×16 one-color frames. Normal
ghosts keep Tighe's existing art, and caught scores and returning eyes are unchanged.

| Build | Frightened art |
|---|---|
| `frightened-ghosts-build-01` | Starting copies of the normal art, so it looks like `ghost-artwork-build-01` |
| `frightened-ghosts-build-02` | Tighe's frightened faces |

Verified in MAME only. Tighe's manual test and any cabinet test are pending.

## Artwork

In `artifacts/graphics/frightened-ghost-artwork/` (local, not in Git):

| Path | Purpose |
|---|---|
| `frightened_frame-1.png`, `frightened_frame-2.png` | The two files to edit |
| `previews/` | Blue and flashing versions of those files, redrawn by the tool |
| `reference-pac-man/` | Original Pac-Man frightened frames |

Use 16×16 pixels and one solid color, with transparent pixels for eyes and mouth. The game
supplies the color. Pixels under 50% opacity are treated as empty.

The two files began as aligned copies of the normal art. During this work Tighe saved
frightened drawings in the older `working-artwork` folder. Corrected copies of those replaced
the unedited starting files: faint pixels cleared and frame 2 moved right by one pixel, the
same corrections Tighe approved for the normal art. Tighe's own files were not changed.

## Pattern storage

The game copies a 2,048-byte table from ROM `$F4C2` to VRAM `$3800`. It has 64 patterns, and
four of them are never displayed:

| Patterns | ROM | Original art | New use |
|---|---|---|---|
| `$F4` | `$FC62-$FC81` | unused wheel | Frightened frame 1 |
| `$F8` | `$FC82-$FCA1` | unused wheel | Frightened frame 2 |
| `$EC`, `$F0` | `$FC22-$FC61` | unused fruit-like shapes | 29 bytes of new code |

The new art therefore needs no additional ROM space and no upload code.

### Why these four are safe

**Disassembly conclusions**, from 6,173 traced instructions:

- Sprite patterns come only from fixed values, masked calculations, three sprite templates and
  the two fruit tables. None gives `$EC-$FB`.
- The fruit index is limited to 8 at `$86D3`, so it cannot read past its tables.
- Only the two copy loops, `$80F0` and `$9039`, refer to the pattern table in ROM.

| User | Patterns |
|---|---|
| Baby Pac-Man, including the death animation | `$00-$50` |
| Ghosts, eyes and caught scores | `$54`, `$58`, `$5C`, `$64`, `$6C`, `$78`, `$80` |
| Fruit scores | `$60`, `$68`, `$70`, `$74`, `$7C`, `$84`, `$88`, `$8C` |
| Fruit | `$90-$CC` |
| Title screens and initials entry | `$0C`, `$2C`, `$D0-$E8`, `$FC` |

**Runtime observation:** the first ten sprites never showed the four patterns during the
original game replay. The power-on memory test fills video memory with every value before any
picture is shown; that is not a display use.

## State selection

| State | `$6008` bit | `$6012` bits | Color | Art |
|---|---|---|---|---|
| Normal | 0 | 0 | ghost color | `$54`/`$58` |
| Frightened | 1 | 0 | `$04` | `$F4`/`$F8` |
| Flashing | 1 | 0 | `$0E`/`$04` | `$F4`/`$F8` |
| Caught | 0 | low bit set | `$0F` | score, unchanged |
| Returning eyes | either | high bit set | `$0F` | `$5C`, unchanged |
| Waiting in the pen | either | high bit set | `$04` or ghost color | `$F4` or `$54`, matching the color |

Ghost 0 uses bit 3 of `$6008` and ghost 3 uses bit 0. In `$6012`, ghost 0 uses bits 0 and 4.

### Changes

1. **Selector, `$BB25-$BB5E`.** Rewritten in its original 58 bytes. It runs on the same ticks
   and skips the same ghosts. If a ghost's frightened bit is set, it adds `$A0`, which turns
   `$54`/`$58` into `$F4`/`$F8`.
2. **Color and art routine, `$FC22-$FC3E`.** Writes a ghost color, then makes its art agree:
   `$04` selects frightened art and any other color selects body art.
3. **Twelve calls redirected** from the sprite writer `$BC66` to that routine: energizer eaten
   (`$BC2C`, `$BC38`, `$BC44`, `$BC50`), frightened ends (`$A668`, `$A677`, `$A686`, `$A693`),
   and waiting in the pen (`$AD4C`, `$B0C6`, `$B4CE`, `$B8AE`).

Without the second and third changes, art would lag behind color by up to three frames, and a
ghost waiting in the pen would keep its normal face while blue.

Sources: `specs/graphics/0030_selector.asm` and `0030_color_art.asm`. A test confirms that the
recorded bytes match them.

## Build

`specs/graphics/0030_frightened_ghosts.json` declares every change. The ROM is built from the
canonical set-1 image through the semantic remapper, with the 0026 colors and Tighe's normal
art from `ghost-artwork-build-01`. The only other changes are the U10 and U12 checksum bytes,
which keep each chip's sum at `$FF`. U11, the MPU ROMs and the sound ROM are original.

```sh
make frightened-ghost-artwork   # redraw previews; never changes the two PNGs
make frightened-ghosts-rom      # build a ROM and print its launch command
make mame-validate-0030
```

Changed art gets the next build number. Unchanged art reuses its existing build. No build is
overwritten.

```sh
cd /home/tighe/projects/BabyPac-ManDX && mame babypac -rompath "$PWD/artifacts/semantic/experiments/frightened-ghosts-build-02/mame-roms" -window -skip_gameinfo
```

MAME warns about wrong checksums for U9, U10 and U12. That is expected.

| File (build 02) | SHA-256 |
|---|---|
| Combined Vidiot image | `80f66a9c84f277e3063087403e85ee002af3808b5881373bdb61bd9f5ed91331` |
| MAME archive | `3b88d4a52f4aebcb21510b11e1306aecb5d8f6c7b51f8aa259cc7ea46634c11d` |

Build 01's combined image is `c84b67f29d11bd56f71ca1de1fea86ef7cae7200d05eacf299d627ffeb5013ff`.

## MAME validation

The recorded 0026 game was replayed on `ghost-artwork-build-01`, on a frightened build with
clearly different temporary art, and on build 02. Results for both frightened builds:

| Evidence, 16,500 game frames | Result |
|---|---|
| Sprite positions, colors and patterns | As expected in every frame: frightened art whenever the color is `$04` or `$0E`, otherwise unchanged |
| Foot animation timing | Unchanged |
| Sound board output and NVRAM | Identical |
| Sprite color values | Identical, leaving out an idle title-screen loop that repeats one value |
| Game RAM | No lasting difference outside the stack and the message queue below |
| Message queue to the MPU board | Six times, two messages queued together swapped order; none was lost |

The queue difference comes from slightly different instruction timing. Both messages are
delivered. Effects on a physical MPU board were not tested.

Further runs with the temporary art checked the same rule in every frame: all three mazes
(levels 2, 3, 4, 5, 6, 9 and 16), a two-player game and attract mode. Levels were set in
emulator memory to reach them quickly. Pinball and the return to the maze are part of the
recorded game.

The first design was rejected by this validation. It missed ghosts waiting in the pen.

## Limitations

- Manual play and cabinet tests have not been done.
- Not seen in these runs: the fourth caught score (16K).
- Eyes and mouth are holes, so dots and walls show through them. A second color would need
  another sprite, which this assignment excludes.
- Four of the 64 original patterns are now taken, so no never-displayed pattern remains.
