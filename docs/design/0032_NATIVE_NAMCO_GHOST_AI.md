# Prompt 0032 — Native Namco ghost AI

Prompt ID: `BABY-PAC-MAN-DX-TIGHE-USE-ONLY-INCREMENTAL-NO-REUSED-UNIQUE-PROMT-ID-0032`
Date: 2026-12-17 (America/New_York). Part 1 of this prompt, reproducible distribution, is
described in `patches/README.md`, `artwork/README.md` and `BUILD_HISTORY.md`.

## Result

`namco-ai-build-01_2026-12-17_1008` gives Baby Pac-Man's four ghosts Pac-Man's targeting,
direction choice and scatter/chase schedule, in native MC6809 code, on top of
`maze-artwork-build-02` (Tighe's maze 1, ghost art and colors).

- All 1,081 ghost decisions captured in MAME across three mazes, two players and levels 1, 2,
  3, 5, 7 and 16 match an independent reference. The reference reproduces all 1,433 decisions
  recorded from the original Pac-Man program.
- Frightened, eyes, ghost-house and tunnel movement stay Bally's. The eyes code was shared, not
  changed, and a replay shows identical movement.
- No video interrupt was missed. The longest interrupt measured 8,084 of 14,915 cycles per frame.

Not done: Tighe's manual test and any cabinet test.

## Namco authority: the original Pac-Man program

Read from the `puckman` program in MAME with `unidasm`, then checked against three recorded
games. Disassembly conclusions confirmed at runtime:

| Address | Behavior |
|---|---|
| `$2966-$29E9` | Choose a direction at a tile: try right, down, left, up (table `$32FF`); skip the reverse of the current direction; skip tiles whose code has both top bits set; keep the smallest squared distance. `SBC HL,DE` / `JP C` lets an equal distance replace the earlier one, so ties go to **up, then left, then down, then right** |
| `$29EA`, `$2A12` | Squared distance: unsigned difference per axis, 8-bit square, 16-bit sum |
| `$2730` | Blinky: the player's tile; scatter `$221D` unless the Elroy flag `$4DB6` is set |
| `$276C` | Pinky: player tile + 4 × direction vector, one 16-bit addition. Facing up, the borrow moves the target **4 up and 4 left** |
| `$27A9` | Inky: player + 2 × vector (same error), then doubled minus Blinky's tile, byte by byte |
| `$27F1` | Clyde: the player, or scatter `$3B40` when the squared distance is below 64 (8 tiles) |
| `$1BD8-$1C4A` | At each tile center the ghost takes its stored direction, its tile advances, and the next decision is made **for the tile ahead** |
| `$1EFE` | A pending reversal flag (`$4DB1-$4DB4`) makes the stored direction the opposite of the travelling one |
| `$0E36` | Scatter/chase phase `$4DC1` 0-7 against a 16-bit frame counter; each change sets all four reversal flags; paused while `$4DA6` (energized) |
| `$070E`, `$0814`, `$330F` | Per-level limits: level 1 ends phases at 7, 27, 34, 54, 59, 79, 84 s; levels 2-4 at 7, 27, 34, 54, 59 s then 18 min and 1 frame; level 5 on at 5, 25, 30, 50, 55 s |
| `$1ED0`, `$1C0B` | No decision in the side tunnels or on tiles colored `$1A` (the no-turn tiles above the house) |

Runtime observations: the counter advances once per frame in play, stops while frightened and
returns to 0 after a death. Tile pairs are row then column, with columns growing to the left.

`tools/ai/namco_reference.py` follows these routines. `make namco-reference` records three
`puckman` games and recomputes every decision of a ghost out of the house, not frightened and
not eyes: 1,433 of 1,433 match.

## Ghost identity

| Record | RAM | Bally ghost | Namco personality |
|---:|---|---|---|
| 0 | `$6015-$6018` | Binky, red | Blinky |
| 1 | `$6019-$601C` | Sly, yellow | Clyde |
| 2 | `$601D-$6020` | Pippy, magenta | Pinky |
| 3 | `$6021-$6024` | Dinky, cyan | Inky (uses Binky's tile even while Binky is in the house, as Inky does) |

## Coordinates and directions

| | Namco | Baby Pac-Man |
|---|---|---|
| Tile | pixel >> 3 (`$2018`) | portrait sprite center >> 3: col = (184 − Y) >> 3, row = (X − 24) >> 3, 16-bit, signed |
| Right, down, left, up | 0, 1, 2, 3 | native `$10`, `$40`, `$20`, `$80` |
| Legal way | tile is not a wall | the corridor record's route entry is nonzero (`$BCBB` offsets 4, 3, 5, 2 plus the route group) |
| Scatter corners | Blinky top right, Pinky top left, Inky bottom right, Clyde bottom left, outside the maze | Binky (21, −3), Pippy (2, −3), Dinky (23, 28), Sly (0, 28) in the 24 × 28 maze |

Targets are signed bytes and are not clamped. Differences use the N and V flags, so they are
exact over the whole signed-byte range; squares and sums are unsigned 16-bit. In these mazes
targets stay between −54 and 77, well inside that range.

**Baby Pac-Man corridors are not on an 8-pixel grid.** Corridor centers fall at every offset
within a tile, so Namco tiles are an adaptation here: the same pixel-to-tile conversion applied
to Baby Pac-Man's own positions.

## Native implementation

Source: `specs/ai/0032_namco_ai.asm`. `tools/ai/build_namco_ai.py` assembles it with LWASM and
places its blocks in reclaimed code. Each block's address is in the build's `build_audit.json`.

| Routine | Bytes | Role |
|---|---:|---|
| `FRAME` | 102 | Once per frame at `$AA81`: scatter/chase counter, phase changes, reversals |
| `REVERSE` | 83 | Reverse each flagged ghost at its next tile center |
| `NAMCO`, `CHOOSE`, `CHEND` | 137 | Decision at a corridor end; then jump to the ghost's original commit code |
| `TARGET`, `AHEAD` | 156 | The four targets and the scatter corners |
| `TILEOF`, `DIST`, `REVDIR` | 76 | Tiles, squared distance, opposite direction |
| `SYNTH` | 80 | Bally's eyes steering, shared by all four ghosts |
| Tables | 60 | Directions, masks, scatter corners, phase limits (seconds), commit addresses |

Integration:

- **Decisions:** the normal decision code of each ghost, at both corridor ends, becomes
  `LDB #ghost / JMP NAMCO`. The regions are `$AC33`, `$AD85`, `$B0FF`, `$B169`, `$B507`,
  `$B561`, `$B8E5` and `$B990`, from the frightened test to the commit jump. No other code jumps
  into them. `NAMCO` returns the next node and direction in the form `$BCBB` uses, so Bally's
  turn filter, movement and collision code run unchanged.
- **Space from the eyes code:** the eyes path's middle part existed four times, at `$ACDC`,
  `$B056`, `$B45E` and `$B83E`. The copies are byte-identical except for the direction operand
  in three places and the final jump. Each becomes `LDA dir,U / JSR SYNTH / JMP commit`. This
  freed most of the space.
- **Frame hook:** `$AA81` `LDA #$01 / JSR $BC5B` becomes `JSR FRAME / NOP / NOP`. `FRAME`
  saves B, X and Y, and ends with the same two instructions.
- **Reserve, left untouched:** `$9FEA` (22 bytes), `$BFED` (19), `$E346-$E372` (45),
  `$FC3F-$FC61` (35, pattern slots `$EC`/`$F0`) and the `$6011` update at `$A1AF` (25). Only
  replaced code reads `$6011`.

### ROM and RAM

- **ROM:** 694 bytes of code and tables in 796 bytes of replaced code, plus the 5-byte hook;
  26 bytes are left as `$FF`. Nothing moves, so no other reference changes. Checksum bytes are
  repaired per chip; the build changes U9, U10, U11 and U12 (maze, ghost art and AI).
- **RAM:** `$600D-$600E` frame counter, `$6027` phase, `$6028` pending reversals, `$6029` last
  interrupt count. No instruction references them, and six MAME runs never wrote them after the
  power-on RAM test. Each decision uses 12 bytes of stack; the lowest stack pointer seen in the
  original was `$63E5`.

### Cycles (MC6809 at 894,886 Hz: 14,915 cycles per frame)

| Measure | Cycles |
|---|---:|
| Decision, measured in MAME (2,354 decisions) | median 971, max 1,792 |
| Decision, bound from the LWASM cycle listing, one pass | about 1,950 |
| Video interrupt, base build | median 824, max 4,566 |
| Video interrupt, AI build | median 729, max 8,084 |
| Four decisions in one frame plus the base maximum, bound | about 12,200 |

Times were taken with read-only memory taps, which see the CPU's local time. A second
candidate pass, used only at a corridor end with no way but back, would add about 1,050
cycles. No reachable record has one; only the empty nodes `$27-$2A` of maze 1 do.

## Implemented and adapted

| Behavior | Status |
|---|---|
| Four chase targets, including both up-direction errors and Clyde's 8-tile rule | Namco, verified |
| Direction order, ties, no reversal, squared distances | Namco, verified |
| Scatter corners | Placed relative to the maze as in Pac-Man |
| Scatter/chase schedule, levels 1, 2-4 and 5 on, reversal at every change | Namco times. The 1-frame scatter at 18 minutes (levels 2 on) is not kept |
| Schedule pause | While any ghost is frightened (Namco: while the energizer runs, so Namco resumes later if every ghost is eaten) |
| Schedule restart | Life, level and pinball starts, when Binky is put back at the start. Ghost-eaten pauses keep it |
| Reversal timing | Next tile center, as Namco. Frightened, eyes, in-house and tunnel ghosts keep the flag until they qualify |
| Decision timing | **Adapted:** Bally decides on arrival at a corridor end, and Namco one tile earlier, so targets are one tile's travel later |
| Dead end | **Adapted:** reverse (Pac-Man has none) |

Not implemented, and still Bally: speeds, Elroy, frightened and eyes movement, house
release, tunnels, and the energizer-start reaction. Namco's no-turn tiles have no equivalent
here. The original Bally AI remains in the stock profile and every earlier build.

## Validation

`make mame-validate-namco-ai` runs nine games and requires every result below.
`make namco-eyes-check` replays the shared eyes routine alone.

| Check | Result |
|---|---|
| Decisions compared with `tools/ai/baby_namco.py` | 1,081 match, 0 mismatch |
| Mazes 1, 2 and 3; one and two players; levels 1, 2, 3, 5, 7, 16 | Covered |
| Phase changes on levels 1, 2 and 5 (emulator fast-forward of the counter) | Every change at its limit; level 1 reaches phase 7, levels 2 and 5 stop at phase 5 |
| Counter while frightened | Never advanced |
| Life, level and pinball starts | Schedule restarted every time |
| Missed video interrupts | None in about 24,000 frames of play |
| Energizers, ghosts eaten, eyes home, play interruptions | 41, 44, 40 and 31 in the runs |
| Eyes routine alone vs `maze-artwork-build-02`, 16,500 frames | Movement, sprites, video memory, sound-board output, color writes and NVRAM identical; RAM differences settle within 2 frames; two neighboring MPU messages swapped, none lost |
| Unit tests (`tests/test_namco_ai.py`) | Targets in four directions, up errors, Clyde's threshold, ties, reversal, walls, off-maze targets, tiles, layout |

Levels were set in emulator RAM, and the fast-forward runs moved the counter in emulator RAM.
These are test setups, not ROM features. The automatic player never cleared a maze, so a level
completion in play was not observed; level starts were.

## Known limitations

- Untested by Tighe and on a cabinet.
- Ghost trajectories differ from the original game by design, so message order and audio
  timing differ. The Prompt 0030 message-order question stays open for the cabinet, and the
  eyes-only replay shows the same kind of neighboring swap.
- Decisions happen at corridor ends, one Namco tile later than Pac-Man's.
- Pinball returns restart the schedule because the game puts the ghosts back. That was observed,
  not designed.

## Commands

```sh
make namco-ai-rom              # numbered, date-stamped build with patches and history row
make mame-validate-namco-ai    # newest build
make namco-eyes-check
make namco-reference           # needs roms/puckman.zip
mame babypac -rompath "artifacts/semantic/experiments/namco-ai-build-01_2026-12-17_1008/mame-roms" -window -skip_gameinfo
```

## Appended 2026-12-17: cabinet result

Tighe ran `namco-ai-build-04_2026-12-17_1525`, which carries this AI with the Pac-Man house
order and his three mazes, on his real cabinet from burned EPROMs and reported that it works
100%. The "untested on a cabinet" limitation above is superseded by that report.
