# Prompt 0026 — Individual ghost colors

Prompt ID: `BABY-PAC-MAN-DX-TIGHE-USE-ONLY-INCREMENTAL-NO-REUSED-UNIQUE-PROMT-ID-0026`
Date: 2026-12-16 (America/New_York)

## Result

An experimental ROM set gives the four original ghosts the requested TMS9928A colors.
Six one-byte color values change, plus one checksum byte. Nothing moves, no instruction
changes length or timing, and ghost patterns, movement and special-state colors stay
original.

| Ghost | Requested | Original normal color | Bytes changed |
|---|---|---|---:|
| Binky (ghost 0) | `$08` medium red | `$06` dark red | 3 |
| Pippy (ghost 2) | `$0D` magenta | `$0D` magenta | 0 |
| Dinky (ghost 3) | `$07` cyan | `$07` cyan | 0 |
| Sly (ghost 1) | `$0A` dark yellow | `$0C` dark green at spawn, `$02` medium green after an energizer or respawn | 3 |

The original game already had four differently colored ghosts. Pippy and Dinky already
matched the request, so only Binky and Sly look different.

**Known visual issue:** `$0A` is also Baby Pac-Man's color. Sly and the player are now
the same yellow, which the level 2 screenshot shows clearly. This follows the assigned
palette; whether it plays well is Tighe's decision.

Not established: Tighe's manual gameplay test and physical cabinet behavior.

## Ghost identity

**Verified in the ROM:** each ghost has one actor record and one sprite attribute table
(SAT) entry. Each movement block reads and writes only its own pair (Prompt 0012).

| Ghost | Record | SAT entry | Color byte | Movement block | Original color |
|---|---|---|---|---|---|
| 0 | `$6015-$6018` | `$1B00-$1B03` | `$1B03` | `$AA81` | red |
| 1 | `$6019-$601C` | `$1B04-$1B07` | `$1B07` | `$AE51` | green |
| 2 | `$601D-$6020` | `$1B08-$1B0B` | `$1B0B` | `$B22F` | magenta |
| 3 | `$6021-$6024` | `$1B0C-$1B0F` | `$1B0F` | `$B617` | cyan |

**Names come from the assignment, not from the game.** No name text was found in the ROM
by searching for relative letter patterns, and no attract or introduction screen names
the ghosts. Two community references,
[StrategyWiki](https://strategywiki.org/wiki/Baby_Pac-Man/Gameplay) and the
[Pac-Man wiki](https://pacman.fandom.com/wiki/Baby_Pac-Man_(game)), say the game never
names them and list them as red, pink, blue and green. The Bally manual was downloaded
but is a scan without searchable text, so it was not checked.

Names were therefore matched by original color, not by record or update order:

- red → Binky, magenta → Pippy and cyan → Dinky, because the requested color has the same hue;
- green → Sly, by elimination. This is the only match with no color evidence behind it.

The record order is Binky, Sly, Pippy, Dinky, so assuming the order in the assignment
would have swapped three ghosts.

## Where the original colors come from

The SAT color byte holds the color in bits 0-3, unused bits 4-6 and the early-clock bit 7.

### Normal colors (three producers per ghost)

| Producer | When | Ghost 0 | Ghost 1 | Ghost 2 | Ghost 3 |
|---|---|---|---|---|---|
| 40-byte sprite template at `$900E`, loaded at `$93F6` and sent to VRAM at `$9499` | Every maze start: new game, next life, next level, return from pinball | `$9011`=`06` | `$9015`=`0C` | `$9019`=`0D` | `$901D`=`07` |
| `LDA #color` in `$A65E-$A693` | Frightened mode ends | `$A665`=`06` | `$A674`=`02` | `$A683`=`0D` | `$A690`=`07` |
| `LDA #color` in the pen branch of each movement block | Eaten ghost is restored in the pen | `$AD49`=`06` | `$B0C3`=`02` | `$B4CB`=`0D` | `$B8AB`=`07` |

Changing only the template would have let Sly turn green after the first energizer.

### Special states (not changed)

| State | Color | Writers for ghosts 0-3 |
|---|---|---|
| Frightened | `$04` dark blue | `$BC2C`, `$BC38`, `$BC44`, `$BC50`, sharing `LDA #$04` at `$BC21` |
| Flashing | `$0E` gray alternating with `$04` | `$A5BC`, `$A5DA`, `$A5FA`, `$A61A` |
| Eaten: score, then eyes | `$0F` white | `$AE47`, `$B225`, `$B60D`, `$BA8E` |
| In the pen while still frightened | `$04` | The pen branch above writes `$04` while the ghost's `$6008` bit is set |

The flashing code reads the color back but compares it only with `$0E` or `$04`, so it
does not depend on the normal colors.

### Are the values shared?

No. Each of the twelve bytes serves one ghost. The template has one user. The builder
follows all control flow and lists all 193 calls to the SAT byte writer. Exactly 21 use a
ghost color offset, and all are declared: 12 special, 8 normal, and the attract-mode title
animation at `$819F`. That animation reuses sprite 0 with its own values. One more call,
`$A51A`, computes its offset but can only reach pattern bytes.

The player (`$1B13`), fruit, score and animation sprites have separate values.

## Implementation

| Address | Member | Before | After | Purpose |
|---|---|---|---|---|
| `$9011` | U9 | `$06` | `$08` | Binky spawn |
| `$9015` | U9 | `$0C` | `$0A` | Sly spawn |
| `$A665` | U10 | `$06` | `$08` | Binky after frightened mode |
| `$A674` | U10 | `$02` | `$0A` | Sly after frightened mode |
| `$AD49` | U10 | `$06` | `$08` | Binky respawn |
| `$B0C3` | U10 | `$02` | `$0A` | Sly respawn |
| `$A000` | U10 | `$08` | `$F4` | Checksum compensation |

- Built from the canonical image with the existing remapper's fixed-size replacement path.
  The experiment adds a profile to a temporary copy of the specification; the canonical
  specification and the `stock`, `classic_plus` and `dx` profiles are unchanged.
- No relocation was needed. Nothing from 0019 or 0025 is included in the ROM. The 0025
  dispatch-table evidence is used only to follow control flow.
- Every original attribute byte has bits 4-7 clear, and the new values keep them clear.
  The builder stops if it finds any of those bits set.
- Each 8 KiB member still sums to `$FF`, as the original `$E032-$E06D` self-test requires.
  The two U9 changes (+2 and −2) cancel, so U9 needs no checksum change.
- All 6,173 traced instructions keep their length, target and cycle count.

### Hashes (SHA-256)

| File | SHA-256 |
|---|---|
| Combined Vidiot image | `9b83ed49ee06799101c4464f220ed670a9319562e51fb70864eb67846fbc31d5` |
| U9 `891-16-u09.764` | `46d2bf3d5a774a380d6d6a29dc702a6480faa17b1e4f7f8ed178077fba4a3a8b` |
| U10 `891-11-u10.764` | `3f8d8c5373f9c8a931361b5dd468f348416c56bf9088f3bedb55508fccbc4ab2` |
| MAME archive | `651d0ca7f5ae6287b4af1dc364cf846f0708cd97d4197bef4f806236939dc242` |
| Original combined image | `78be881c35477f75d534e59b108a2954d580565b41b277818dc250e0b30c1f9e` |

U11, U12, the MPU ROMs and the sound ROM are byte-identical to the original.

## MAME validation

`tools/mame/bpdx0026_ghost_colors.lua` plays the game. It reads game RAM to decide what to
do but acts only through MAME's cabinet inputs: coin, start, joystick and playfield
switches. It writes no memory. There is no simulated ball, so playfield switches close in
an order chosen by the script; the joystick play in the maze is continuous.

One recorded 17,000-frame game was replayed on stock twice and on the new ROM once:

1. Maze 1, then out through an escape lane using the joystick.
2. Ball launched, all four energizers earned, ball drained, return to the maze.
3. Energizers eaten and ghosts caught several times, with lives lost in between.
4. Maze 1 cleared and level 2 started.

### Compared with stock

| Evidence | Result |
|---|---|
| Stock replayed twice | Identical |
| WAV, all Vidiot PIA writes, NVRAM | Identical |
| Game RAM, every frame | Identical except `$610B` and `$610F`, the template copies of the two changed spawn colors |
| Sprite Y, X and pattern bytes for the first ten sprites, every frame | Identical |
| Sprite color writes: order, frame, writer, address | Identical; only the declared values differ |
| 56 complete VRAM samples | Only `$1B03` and `$1B07` differ, so sprite patterns and backgrounds match |
| 4,250 sampled screens | Only three color swaps: dark red → medium red, and both greens → dark yellow |

Identical RAM and sprite positions in every frame mean movement, collisions, scoring and
random behavior were unchanged in this game.

### States seen in this game on the new ROM

Number of state changes observed:

| Transition | Binky | Sly | Pippy | Dinky |
|---|---:|---:|---:|---:|
| Normal → frightened (`$04`, flashing `$0E`) | 6 | 7 | 6 | 5 |
| Frightened → assigned color | 4 | 5 | 5 | 3 |
| Caught (`$0F`) | 3 | 2 | 2 | 4 |
| Eyes, then restored | 3 | 2 | 2 | 4 |
| Level 2 start in assigned color | yes | yes | yes | yes |

Every normal-color producer ran for every ghost. Also seen: a new life, the return from
pinball, and a ghost restored in the pen while still frightened (Binky, Pippy and Dinky).

**Supported only by static analysis on the new ROM:** Sly restored in the pen while still
frightened (`$B0C6` writing `$04`). It was observed on stock in another scripted game and
that code is unchanged. Levels above 2, the second player, and a ghost's early-clock bit
were also not exercised; all levels use the same color code.

### Screenshots

Stock above, 0026 below, same input and same frame.

![Stock and 0026 ghost colors in six states](images/0026_ghost_colors_stock_vs_0026.png)

| Screenshot | Frame | Stock colors (ghosts 0-3) | 0026 colors |
|---|---:|---|---|
| Normal | 6684 | `06 02 0D 07` | `08 0A 0D 07` |
| Frightened | 4160 | `04 04 04 04` | `04 04 04 04` |
| Flashing | 4368 | `0E 0E 0E 0E` | `0E 0E 0E 0E` |
| Eyes (ghost 3) | 4548 | `04 04 04 0F` | `04 04 04 0F` |
| Recovered | 6688 | `06 02 0D 07` | `08 0A 0D 07` |
| Level 2 | 15636 | `06 0C 0D 07` | `08 0A 0D 07` |

MAME's palette approximates the TMS9928A; the CRT may look different.

## Additional finding: returning from pinball

Earlier documents list the return from pinball to video as not reproducible. It works in
MAME with ordinary inputs: use an escape lane, close the right-flipper switch to launch,
close the drop-target, top-loop and inside-outlane switches, then the outhole. The game
returns to the maze with the earned energizers and the escape lanes closed. Which switch
earns which energizer was not worked out, and the saucers were not tested.

## Build, validate and play

```sh
make ghost-colors-0026
make mame-validate-0026
```

```sh
cd /home/tighe/projects/BabyPac-ManDX && mame babypac -rompath "$PWD/artifacts/semantic/experiments/0026-individual-ghost-colors/mame-roms" -window -skip_gameinfo
```

MAME warns about wrong checksums for `891-16-u09.764` and `891-11-u10.764`. That is
expected. The builder refuses to replace an existing output that differs.

Suggested manual checks: colors at maze start, after an energizer runs out, after a ghost
is eaten and returns, after losing a life, and on level 2; and whether Sly is easy enough
to tell from Baby Pac-Man.

## Remaining limitations

- Automated MAME evidence covers one game. Tighe's test and a cabinet test are pending.
- Sly and Baby Pac-Man share a color.
- The four-sprites-per-scanline limit and its dropouts are as in the original.
- This is an experiment, not a production profile. Promotion needs Tighe's approval.
