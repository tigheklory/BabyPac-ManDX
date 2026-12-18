# Sprite pattern map and spare slots (2026-12-18)

Tighe drew directional ghost bodies and returning eyes (`make eye-artwork`) and asked for a
full sprite map to find unused sprite patterns. This is a follow-up request; it has no prompt
ID. Build examined: `namco-ai-build-04_2026-12-17_1525`.

## Tools

- `tools/graphics/sprite_map.py` (`make sprite-map [BUILD=...] [CENSUS="file ..."]`) draws all
  64 patterns upright with their pattern number, ROM address, static role and census counts:
  `artifacts/graphics/sprite-map/<build>/sprite_map.png` and `sprite_map.csv` (local only,
  ROM-derived art).
- `tools/mame/sprite_census.lua` is a read-only MAME census of displayed patterns, the
  title-with-ghost overlap and pattern-table writes. With `CENSUS_PLAYER` it uses the 0026
  automatic player.

```sh
CENSUS_OUT=attract.txt mame babypac -rompath <build>/mame-roms -video none -nothrottle \
  -seconds_to_run 600 -autoboot_script tools/mame/sprite_census.lua
CENSUS_OUT=play.txt CENSUS_PLAYER=$PWD/tools/mame/bpdx0026_ghost_colors.lua \
  BPDX_CAPTURE_DIR=<scratch> BPDX_FRAMES=60000 mame babypac ... -autoboot_script tools/mame/sprite_census.lua
make sprite-map CENSUS="attract.txt play.txt"
```

## Runs (runtime observations, MAME 0.276, headless)

- **Attract only:** 600 emulated seconds (35,954 frames).
- **Automatic play:** 60,000 frames. This covers coin and start, maze play, deaths, the
  pinball sections, levels 1-3, game over and the following attract mode. It was run twice and
  the counts agreed except for a few frames.
- **Not exercised:** two players, levels above 3 (so later fruit and most scores), and the
  first frames of the power-on self-test. The self-test briefly shows every slot, so the census
  starts at frame 600.

## The map

Pattern numbers are TMS9928A names (16×16 pattern = name / 4). ROM address = `$F4C2 + name × 8`.

| Patterns | Use | Census |
|---|---|---|
| `$00-$3C` | Baby Pac-Man (`$0C`, `$2C` also on title screens) | all seen |
| `$40-$50` | Baby Pac-Man death animation | all seen |
| `$54`, `$58` | Ghost body frames (Tighe's art) | seen |
| `$5C` | Returning eyes | seen |
| `$64`, `$6C`, `$78`, `$80` | Caught-ghost scores 2000, 4000, 8000, 16K | seen |
| `$60`, `$68`, `$70`, `$74`, `$7C`, `$84`, `$88`, `$8C` | Fruit scores 1000 to 50K | only `$60` seen (level 1-3 fruit) |
| `$90-$CC` | Fruit, two patterns overlaid per fruit for two colors | only the cherry `$90`/`$94` seen |
| `$D0-$E8` | Title screens and initials entry | seen only in attract, game over and initials (mode `$80`/attract) |
| `$EC`, `$F0` | ROM bytes now hold 0030 code and reserve; the VRAM slot is never displayed | not seen |
| `$F4`, `$F8` | Frightened frames (Tighe's art) | seen |
| `$FC` | Title/initials by static analysis (a left arrow) | **not seen** |

## Findings

- **No title/initials pattern was ever on screen together with a ghost pattern** in 60,000
  frames of play. Runtime observation.
- **The game copies the whole 2,048-byte table to VRAM again many times**, from the copy loop
  at `$9039-$904B`. This happened 215 times in the play run:
  - at the start of maze screens (mode `$81` and `$89`);
  - at game start (`$80`);
  - about every 49 frames on the attract "pinball features" screen.

  Power-on copies come from `$E0EB`/`$E113` (RAM test) and `$8100`. Runtime observation.
- **Disassembly conclusion (0030):** no code displays `$EC`-`$F8` except the new frightened
  frames, and the fruit index is limited to 8.

## Spare slots for directional ghosts

Tighe's art needs 9 new patterns:
- **6 bodies:** moving left reuses `$54`/`$58` unchanged.
- **3 returning eyes:** one direction can replace `$5C`.

**Candidate slots** (proposal):

| Slots | Count | How |
|---|---:|---|
| `$EC`, `$F0` | 2 | Never displayed. Write the ghost art into VRAM at run time; the ROM bytes there stay code |
| `$D0-$E8` | 7 | Title and initials only. Overwrite in VRAM after each maze-screen table copy; the game's own copy loop restores them for attract and initials |
| `$FC` | 1 | Possible 10th, if disassembly confirms it is never displayed |

That is 9, exactly enough, or 10 with `$FC`.

**Before building**, these must be shown by disassembly:
1. Every path into attract, game over and initials entry runs the `$9039` copy before showing
   `$D0-$E8`.
2. No maze or pinball screen ever shows `$D0-$E8`.
3. Two-player and later levels do not use them.

**ROM space is the next limit.**
- The new art is 9 × 32 = 288 bytes in full. Only about 110 free bytes are known.
- Tighe's bodies differ from the originals only in portrait rows 5-7, so storing only the
  changed rows, plus the copy code, should fit in far less. More reclaimed space may still be
  needed.
- The TMS9928A has no sprite mirroring, so left and right cannot share a pattern.

## Update 2026-12-18: Tighe's review and duplicates

- **Physical knowledge from Tighe:**
  - All the fruit patterns (`$90-$CC`) and their scores appear in normal play after enough dots
    and other conditions; the census simply did not reach them.
  - `$D0-$E8` are never seen during gameplay, so they can be swapped between gameplay and
    attract. The same applies to `$EC`, `$F0` and `$FC`.
- **Duplicates (verified, byte-identical in the ROM table):**

  | First | Copies |
  |---|---|
  | `$00` | `$08` |
  | `$04` | `$14`, `$24`, `$34` |
  | `$10` | `$18` |
  | `$20` | `$28` |
  | `$30` | `$38` |

  The pattern is four Baby Pac-Man directions × four animation frames. Frame 2 repeats frame 0,
  and every direction's frame 1 is the same closed circle. The 7 copies are free only if every
  piece of code that computes these names is changed to use the first copy. That is not yet
  found or verified; the names come from masked calculations (0030).
- **Mirroring (verified):** a TMS9928A sprite attribute entry is only Y, X, pattern name, and
  color with the early-clock bit. There is no flip or mirror bit. Namco's Pac-Man hardware can
  flip sprites; Baby Pac-Man instead stores mirrored copies as separate patterns, which is why
  some Baby Pac-Man frames are mirrors of others. Every mirrored view costs its own slot.
- **Slots now available or obtainable:**

  | Slots | Count | Condition |
  |---|---:|---|
  | `$D0-$E8`, `$EC`, `$F0`, `$FC` | 10 | Swapped in for gameplay and restored for attract |
  | The 7 duplicates | 7 | After the Baby Pac-Man animation code is changed |

  That is 10 + 7 = 17, against 9 needed for the directional ghosts.

## How Pac-Man chooses a ghost's sprite (disassembly conclusion, `puckman` program)

- **`$154B-$15B1`, once per frame:**
  - Every ghost first gets the frightened sprite `$1C + d`, where `d` is the wiggle toggle at
    `$4DC0`.
  - Then, for each ghost not frightened (`$4DA7+g` = 0), or returning as eyes (`$4DAC+g` ≠ 0),
    the sprite becomes `$20 + 2 × orientation + d`. The orientation is at `$4D2C+g`, and the order
    is right 0, down 1, left 2, up 3. The returning eyes use the same body sprites, drawn in a
    palette that hides the body.
- **The orientation is the direction chosen for the next tile**, not the current travel
  direction:
  - At a tile center (`$1BD8-$1C4A` for Blinky), the ghost takes the direction decided earlier:
    `$4D14` ← `$4D1E`, and the previous orientation `$4D28` ← `$4D2C`.
  - It then queues the decision task (`RST $28`, task 8).
  - The task (`$2748-$2768` for Blinky) writes the newly chosen direction to `$4D1E` and
    `$4D2C`.
  - So the eyes point where the ghost will turn at the next tile, while the body still travels
    the old way.
- **Reversals** (`$0C66` and others) set `$4D28` and `$4D2C` together, so the eyes flip at once.
- **Baby Pac-Man's AI (0032) decides on arrival at a corridor end**, one tile later than Pac-Man.
  To match Pac-Man's eyes exactly, the decision would have to be made one tile early and kept
  per ghost until the corridor end. That is also Pac-Man's own decision timing. It needs 4 more
  RAM bytes, which must first be verified as unused. Proposal only.
