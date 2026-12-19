# Directional ghost eyes

Tighe's request (2026-12-18), follow-up work with no prompt ID: give the ghost bodies and the
returning eyes Pac-Man-style directional eyes, using his art in
`artifacts/graphics/directional-eyes-artwork/` (`make eye-artwork`). Base build:
`namco-ai-build-04_2026-12-17_1525`. Background: `docs/design/SPRITE_PATTERN_MAP.md`.

Plan agreed with Tighe, safest first:

1. Code checks; load the art into borrowed sprite slots without displaying it.
2. Directional eyes from the current direction.
3. Pac-Man's look-ahead: decide one tile early and show the planned direction (AI change).
4. The same for the returning eyes.

## Art needed (verified from Tighe's files)

- Moving left reuses `$54`/`$58` unchanged. Right, down and up are 6 new body patterns.
- Each direction's two wiggle frames differ from the originals only in bytes 3-12 of the
  pattern, and those bytes are identical in both frames: 10 bytes per direction.
- The returning eyes differ from `$5C` in bytes 2-11 and 19-26: 18 bytes per direction. One
  direction can replace `$5C`, so 3 new patterns are needed.
- In total: 9 new patterns, built at run time from 84 bytes of art.

## Step 1 checks (done)

### Where VRAM sprite patterns come from (disassembly conclusion)

- `$9037-$9053` copies the 2,048-byte table `$F4C2` to VRAM `$3800`.
  - It masks IRQ (`ORCC #$10`) and writes through the VDP ports with direct page `$40`.
  - It unmasks and returns with `ANDCC #$EF` / `PULS D,X,Y,PC` at `$9051`.
- Its only caller is `BSR` at `$90AC`, inside the screen-clear routine `$90A5`. That routine
  copies the table and then clears the name table, and it is used by every screen change.
- The attract sequence `$82EC` also calls `$90AC` directly, after its screen routine.
- Power-up uses its own copy at `$80F0`.

### Who displays the title patterns

**Runtime observation:** about 96,000 frames of attract and automatic play. Every write of
`$D0-$E8`, `$EC`, `$F0` or `$FC` into a sprite-attribute pattern byte was traced:

| Writer | Patterns | When |
|---|---|---|
| `$A24F-$A264` via `$BC66` | `$D0`, `$D4`, `$D8` (the blue speed lines) | attract, `$602A` = `$00` |
| `$8358` (direct VDP write, every frame) | `$DC`/`$E0` animation | attract title, `$602A` = `$80` |
| `$84BB` from `$82EE` (15-byte table at `$84EB`) | `$DC`, `$E4`, `$E8` | attract title, `$602A` = `$80` |

- `$EC`, `$F0` and `$FC` were never written as pattern numbers. The `#$FC` at `$8C09` is a
  coordinate.
- After a game ends, the four ghost sprites stay in the table with their old patterns, parked
  off screen at Y = `$CF`, while attract shows the title patterns. They are not visible.

### Game in progress: `$602B` bit 7

- **Disassembly conclusion:**
  - The one-player start (`$87F6`) and the two-player start (`$880E`) set the bit.
  - Game over (`$8A73`) clears it.
  - The main loop at `$817D` sends the program to attract when it is clear.
- **Runtime observation:**
  - The RAM image was captured at each of 468 table copies, and each copy's period was
    classified by the visible sprites shown before the next copy.
  - 165 periods showed title patterns, 69 showed ghost patterns, and none showed both.
  - `$602B` bit 7 was 0 at every title copy and 1 at every ghost copy.

### Design for step 1 (proposal)

- Replace the 4 bytes at `$9051` (`ANDCC #$EF` / `PULS D,X,Y,PC`) with `JMP EYES`.
- `EYES` runs with IRQ still masked, right after the full table copy:
  - if `$602B` bit 7 is set, it writes the 9 eye patterns into VRAM slots `$EC`, `$F0` and
    `$D0-$E8`;
  - then it ends with the same `ANDCC #$EF` / `PULS D,X,Y,PC`.
- No pattern number is changed in step 1, so nothing displays the new art yet.
- When a game ends, the next screen change copies the original table back.
- Validation:
  - attract and initials are pixel-identical to the base build;
  - a replayed game matches in movement, RAM and sprite attributes;
  - VRAM differs only in the 9 slots, and only while a game is in progress.

## ROM space (open decision)

- **Needed:** 84 bytes of art, about 20 bytes of slot headers, and about 60-90 bytes of
  loader code. Roughly 170-200 bytes in all, before steps 2-4 add pattern selection.
- **Known free:** `$9FEA` (22), `$BFED` (19), `$E346-$E372` (45), and `$FC3F-$FC61` (35, inside
  slot `$F0`'s ROM bytes, which become free because slot `$F0` will be loaded from elsewhere).
  Optionally `$A1AF` (25, a now-unread update of `$6011`). About 120-145 bytes, in fragments.
- **A coverage run cannot find dead code:** the automatic player never reached maze 3, game
  over or higher levels in that run, so "never read" was not evidence of "never used".
- **Options:**
  1. **Pack the maze bitmaps** into per-maze tile dictionaries. This frees about 4.7 KiB.
     - The change affects only maze drawing, and the existing maze validator checks every
       level pixel by pixel.
     - It is the largest change, but it also covers later needs.
  2. **Merge the four identical 32-byte ghost movement blocks** (`$AC9C`, `$B016`, `$B41E`,
     `$B7FE`) and the code pairs `$A2F0`/`$A3AC`, `$A810`/`$A85C`, `$A8AB`/`$A8F7`,
     `$BF80`/`$BFB0`.
     - This frees about 100-200 bytes.
     - Each block jumps to ghost-specific targets, so the merge touches per-frame ghost code.
  3. **Do the returning eyes first** in the known free space, then the bodies after option 1
     or 2.

**Decision (Tighe, 2026-12-18): pack the mazes.**
- Done as `maze-pack-build-03_2026-12-18_1134`; see `docs/design/MAZE_PACKING.md`.
- 3,610 contiguous bytes are free at `$D176-$DF8F`, and the build is identical to
  `namco-ai-build-04` in every MAME check.
- The eye loader will be built on top of it.

## Step 1 built: `directional-eyes-build-01_2026-12-18_1139`

**Base:** `maze-pack-build-03`. Hashes are in `BUILD_HISTORY.md`.

**Art:**
- Tighe's frames were imported into `artwork/ghosts/directional-eyes/` (`make
  import-eye-artwork`).
- The 8 body frames are tracked whole.
- The returning eyes are tracked only as his pixel changes from the original `$5C`, as with his
  mazes.
- Each of the 9 slots reproduces his working frame pixel for pixel. The left-facing bodies
  equal `$54`/`$58`.

**Change** (`specs/graphics/eyes_load.asm`, `specs/graphics/eyes_01.json`, `make eyes-rom`):
- `$9051-$9054`, the end of the table copy, becomes `JMP EYES`.
- `EYES` turns interrupts back on, as before.
- If `$602B` bit 7 is set, it writes 9 patterns of 32 bytes each, with IRQ masked per slot:

  | Slots | Art |
  |---|---|
  | `$D0`/`$D4` | right, frames 1 and 2 |
  | `$D8`/`$DC` | down |
  | `$E0`/`$E4` | up |
  | `$E8` | returning eyes, right |
  | `$EC` | returning eyes, down |
  | `$F0` | returning eyes, up |

- Loader and table: 338 bytes at `$D176-$D2C7`. 3,272 bytes stay free at `$D2C8-$DF8F`.
- Nothing displays these patterns yet. The left returning eyes will replace `$5C` when eyes are
  displayed.

**Validation** (`make mame-validate-eyes`; runtime observations, MAME 0.276, headless):

| Run | Frames | Result |
|---|---:|---|
| Attract, 600 s | 35,255 | Borrowed slots held the original patterns in every frame. Screenshots at 8 points are pixel-identical to `maze-pack-build-03`. |
| Automatic play | 60,000 | 55,024 game frames, with the eye art loaded in 54,910 |

In the automatic play run:
- The other 114 game frames are 78 gaps of at most 13 frames, during the table re-copy at screen
  changes.
- No title or initials pattern was shown while its slot held eye art, and no borrowed slot was
  displayed during a game.
- VRAM outside the 9 slots always equalled the ROM table (1,977 full checks).

**AI suite on this build:** 1,167 decisions matched with 0 mismatches, and 0 missed
interrupts in 9 runs. The longest interrupt was 9,205 cycles, and 2,577 decisions were timed.
These figures are identical to `namco-ai-build-04`.

**Not done:** a replay against the base. The loader adds about 5,000 cycles of work at each
in-game screen change, so a frame-exact replay is not expected. Tighe has not played this
build, and there is no cabinet test. There is nothing visible to test yet.

**Tighe's test (2026-12-18):** he played `directional-eyes-build-01` in MAME from level 1 to
level 3 and reported that everything seemed fine. His first report of "maze 1 with different
paths" and a wrong death sound came from the first version of `tools/mame/start_on_level.lua`,
which changed the level at a fixed frame after his game had already started (see
`AGENTS_LOG.md`). Not tested on the cabinet; Tighe will burn chips after the last step.

## Step 2: eyes from the current direction

### Direction encoding on the installed screen

**Runtime observation** (MAME screenshot against the sprite table, frame 1500 of a game):
- screen x ≈ 190 − native Y and screen y ≈ native X + 13, which is MAME's `rotate="90"`.
- So, in the ghost records (`$6015 + 4 × ghost`, byte 0):

  | Value | Native | Installed screen | Body |
  |---|---|---|---|
  | `$20` | Y increases | left | `$54`/`$58` (original) |
  | `$10` | Y decreases | right | `$D0`/`$D4` |
  | `$40` | X increases | down | `$D8`/`$DC` |
  | `$80` | X decreases | up | `$E0`/`$E4` |

- A ghost waiting in the pen showed `$00`; anything other than `$10`/`$40`/`$80` keeps the
  left-facing art.

### Who writes ghost patterns

**Runtime observation:** every write to the four ghost pattern bytes during 60,000 frames of
automatic play, with the caller taken from the stack:

| Writer | Patterns | Role |
|---|---|---|
| Selector `$BB25` (0030) | `$54`/`$58`, `$F4`/`$F8` | every fourth video interrupt |
| Color and art routine `$FC22` (0030) | `$54`/`$58`, `$F4`/`$F8` | energizer, end of fright, pen |
| `$AD40`, `$B0BA`, `$B4C2`, `$B8A2` | `$54` | pen code; always followed by a `$FC22` call |
| `$949B` | `$54`/`$58`, `$0C` | the sprite template copy at the start of each life |
| `$A51D` | `$5C` | returning eyes |
| `$AE3A`, `$B218`, `$B600`, `$BA81` | `$64`, `$6C`, `$78`, `$80` | caught scores |

**Disassembly conclusion:** nothing branches into `$BB26-$BB5E` or `$FC23-$FC3E`; `$BB25` is
entered by falling through from `$BB23`, and every exit goes to `$BB5F`.

### Change (`specs/graphics/eyes_display.asm`, `specs/graphics/eyes_02.json`, `make eyes-display-rom`)

- `$BB25` becomes `JMP ESEL`. `ESEL` is the 0030 selector with the same ticks, the same skips
  (scores, eyes, pen) and the same frightened art. The only change is that a body ghost gets the
  pattern for its direction, plus the same frame offset (0 or 4).
- `$FC22` becomes `JMP ECOL`. `ECOL` writes the color as before. It then keeps the frame shown
  and picks frightened art for color `$04`, or otherwise the body for the ghost's direction. Any
  pattern that is not a body or frightened frame gets exactly the 0030 treatment. Without this,
  the old `AND #$5F` would have turned `$D0` into Baby Pac-Man's `$50`.
- The step 1 loader is unchanged. The returning eyes still use `$5C`; they are step 4.
- The pen code's direct `$54` writes and the start-of-life template are left alone. Both are
  followed by a selector or `$FC22` pass.
- The selector still runs on every fourth interrupt. So a moving ghost can show its old
  direction for up to 3 frames after a turn, about 50 ms.

### Step 2 built: `directional-eyes-build-02_2026-12-18_2103`

- **Base:** `maze-pack-build-03`; step 1's loader is included unchanged. Hashes are in
  `BUILD_HISTORY.md`.
- **Compared with step 1, only these bytes differ:**
  - the two hooks, `$BB25-$BB27` and `$FC22-$FC24`;
  - the code area `$D176-$D37D`, where the eye table moved after the new code;
  - the U10, U11 and U12 checksum bytes.
  - U9 is identical to step 1.
- **Space:** loader, art and selector take 520 bytes at `$D176-$D37D`. 3,090 bytes stay free at
  `$D37E-$DF8F`.
- **Unit test:** `tests/test_maze_pack.py` `EyesDisplay`.

**Validation** (`make mame-validate-eyes-display`; runtime observations, MAME 0.276, headless):

| Check | Result |
|---|---|
| Attract, 600 s, sprite table every frame vs step 1 | 35,255 of 35,255 frames identical; 8 screenshots identical |
| Ghost showing a borrowed slot without its art | 0 (attract and play) |
| Frightened ghost showing a body | 0 in 42,566 frightened frames |
| Patterns shown by ghosts | only known ones; no `$50`, `$40`, `$44` or other strays |
| Body frames by direction | left 19,138, down 13,234, up 10,476, right 9,266 |
| Moving ghost showing an old direction | at most 3 moving frames; 645 turns, 210 of 1, 194 of 2, 241 of 3 |
| AI suite | 1,167 of 1,167 decisions, 0 missed interrupts, longest interrupt 9,213 cycles (step 1: 9,205) |

Notes from the play run (60,000 frames, 55,024 in games):
- **Still ghosts.** Agreement over all body frames is 42,269 of 52,114. Most of the rest are
  still ghosts:
  - At READY the four ghosts stand at their start positions with the original left art, and
    the selector does not run. Ghost 0's direction byte is already `$80` (up). This happens
    once per life, about 125 frames each.
  - A ghost that turned within the 3 frames before Baby was caught keeps its previous
    direction during the death freeze (3 cases, 52-53 frames). The ghost moved one pixel on the
    first of those frames and stood still for the rest, so it showed the old direction while
    moving on 1 frame.
- **Checker corrections, made during this work.**
  - Lag first counted every mismatch frame, then every frame after the first move. Both
    counted these still periods, so the first two runs reported a false failure.
  - The checker now counts only frames in which the ghost moved.
- **Correction to step 1's record.**
  - Step 1 was screenshot-identical in attract, but not frame-identical. Compared with
    `maze-pack-build-03`, the title Baby's mouth frame (`$DC`/`$E0`, sprite 4) changes one frame
    earlier or later in 382 of 35,255 attract frames. Its path is the same.
  - Cause (hypothesis): the loader adds a few cycles to every table copy, which shifts
    main-loop timing.
  - Step 2 adds nothing to attract.

Not done: Tighe's MAME play of this build, and no cabinet test.

**Options for later, not built:**
- Run the selector every frame, so there is no lag. That costs about 170 cycles per interrupt.
  It would also show directions during periods when the original never updates ghost art.
- Show each ghost's start direction during READY.

**Tighe's test of step 2 (2026-12-18):** he played `directional-eyes-build-02` in MAME: "it looks
good". He asked to move on to step 3.

## Step 3: Pac-Man's look-ahead

### What Pac-Man does (disassembly conclusion, from the sprite-map work)

- A ghost's direction for a tile is decided at the tile before it, using the targets of that
  moment.
- The ghost's sprite shows that planned direction (`$1BD8-$1C4A`, `$2748-$2768`).
- The 0032 AI here decided on arrival at a corridor end, one tile later. That was documented
  as an adaptation.

### How Baby Pac-Man's ghosts reach a corridor end (disassembly conclusion)

- Each ghost's node (`$6016 + 4 × ghost`) indexes a 10-byte corridor record at `[$603C]`. Bytes 0
  and 1 are the low and high ends of the moving coordinate.
  - Nodes up to `$2A` run along native X (`$AB88`).
  - Larger nodes run along native Y (`$AB38`).
  - `$2B` and `$2C` are the side tunnels.
- On reaching the low end, the code sets route group `$600F` = 0 (`$AD74`). The high end sets 4
  (`$AC22`). Either then reaches the ghost's `LDB #ghost / JMP NAMCO` stub, unless the ghost is
  frightened or returning as eyes.
- `NAMCO` (`$AC38`) leaves through `CHEND` to the ghost's commit code (`COMMITS`, `$B56E`) with
  A = node and B = direction.

### RAM for the plans

- **Runtime observation:** `$6230-$63D7` was never read or written after the power-on RAM test,
  over 60,000 frames of play and 600 s of attract.
  - The automatic player's own Lua reads of all RAM, once per frame, were discounted: every
    byte showed exactly that count.
- **Disassembly conclusion:** the two 128-byte rings at `$6130` and `$61B0` mask their index with
  `$7F`, so they end at `$622F`. The lowest stack pointer seen was `$63D8`.
- **Used:** `$6230-$6233` planned direction, `$6234-$6237` planned node, `$6238-$623B` key, one
  byte of each per ghost.
  - A key of 0 means no plan; otherwise it is the node, plus `$80` for the high end.
  - The game never initializes this RAM, so the table copy clears the keys at every in-game
    screen change.

### Change (`specs/graphics/eyes_03.json`, `eyes_copy.asm`, `eyes_lookahead.asm`)

- **`$AA81` `JSR $B995` (the AI's frame routine) → `JSR EFRAME`.** `EFRAME` runs the AI's frame
  routine first, so the schedule and reversals happen as before. Then, for each ghost:
  - **Drop the plan** if the ghost is frightened, returning as eyes, in the house or in a
    tunnel, or its direction does not run along its corridor's axis.
  - **Keep the plan** if it is already planned for this corridor end.
  - **Make a plan** when the ghost is within 8 pixels (one tile) of the end it is heading for.
    The plan is the AI's own choice for that end:
    - the same `TARGET`, `TILEOF`, `DIST` and `REVDIR` routines;
    - a copy of `CHOOSE`/`CHEND` that takes the route group from its frame and returns instead
      of committing;
    - the ghost placed at the end's position.
  - **Drop any older plan** otherwise.
- **`$AC38` (`NAMCO`'s first two instructions) → `JMP NCHECK`.**
  - If the ghost holds a nonzero key for this node and end, its plan is committed exactly as
    `NAMCO` commits, through the same commit code.
  - Otherwise `NAMCO` runs as before.
- **`$BB25` and `$FC22`:** step 2's selector and color routine show the plan whenever the key
  names the ghost's current node, and the current direction otherwise.
- **`$9043` (`SEI / STB / STA` in the table copy) → `JMP NCOPY`.**
  - In attract, the same instructions then the original loop; `$9051` is back to its original
    bytes.
  - In a game, the copy writes ROM patterns `$00-$CF`, Tighe's `$D0-$F3` from the eye table, then
    ROM `$F4-$FF`, and clears the keys.
  - This fixes a step 1 and 2 glitch. The copy keeps IRQ masked for about 2.5 frames while the
    display keeps drawing. Because step 1 wrote the eyes after it, a ghost showing a borrowed
    slot could show a title pattern for about a frame at a screen change. Step 3's validation
    caught one such frame; step 2's run had happened to miss it.
- **Space:** 1,030 bytes at `$D176-$D57B`; 2,580 bytes stay free at `$D57C-$DF8F`.

### Builds

| Build | Status |
|---|---|
| `directional-eyes-build-03_2026-12-18_2233` | Superseded, smoke test only: dropping a plan wrote 0 every frame |
| `directional-eyes-build-04_2026-12-18_2235` | Superseded. **Bug:** at a low end, node `$00` (Binky's start) gave key `$00`, the "no plan" value, so the arrival check committed an empty plan (node 0, direction 0) and Binky stuck in the house each life. Found from the AI suite's "other" count, 17,553 against 1,255 for step 2 |
| `directional-eyes-build-05_2026-12-18_2241` | Superseded. Key check fixed (a key must be nonzero); one frame of title art in a slot at a screen change |
| `directional-eyes-build-06_2026-12-18_2248` | **Current.** Copy writes the eyes itself. PASSED |

Builds 03-05 came from working revisions of the step 3 sources that were not committed. Their
listings and declared specs are in their build folders.

### Validation of build 06

`python3 tools/mame/validate_eyes_display.py <build> --previous <step 2 build>`. Runtime
observations, MAME 0.276, headless.

| Check | Result |
|---|---|
| Plans checked against the reference | 1,451 of 1,451 match. The reference is `tools/ai/baby_namco.py`, from RAM at the moment the plan was made, with the ghost at the corridor end |
| Commits made from a plan | 1,332 of 1,332 equal their plan |
| Commits without a plan | 1, matching the reference at arrival |
| Arrivals using a plan (eyes check) | 1,769, every one with a nonzero key naming the ghost's node and end |
| Other commit paths (house, tunnels, frightened, eyes) | 1,200, against step 2's 1,255 |
| Missed video interrupts | 0 in 9 runs. Longest interrupt 8,308 of 14,915 cycles; longest decision 1,750 |
| Ghost showing a borrowed slot without its art | 0 |
| Frightened ghost showing a body | 0 in 42,655 frightened frames |
| Moving ghost showing a direction other than its plan or travel | at most 4 moving frames (selector every fourth interrupt) |
| Eyes showing the plan ahead of the turn | 6,355 ghost frames |
| Attract, 600 s, compared with step 2 | sprite table differs only in sprite 4's pattern byte (the title Baby's mouth frame) in 362 of 35,255 frames, and its path is identical; 8 screenshots identical. Compared with `maze-pack-build-03`: 274 frames, the same byte |

Checks added during this step:
- every arrival that uses a plan must have a valid key;
- the count of other commit paths must stay near the previous step's;
- attract may differ only in the mouth-frame byte.

The AI suite now also records plans (`plans.bin`) and times plan decisions. On builds without
the planner, nothing is written there.

**Behavior change (by design):** ghosts now decide one tile before a corridor end with the
targets of that moment, as in Pac-Man, instead of on arrival. Paths therefore differ slightly
from `namco-ai-build-04`. The 0032 limitation "decisions one Namco tile later than Pac-Man's"
no longer applies to this build.

Not done: Tighe's MAME test of build 06, and no cabinet test.

**Tighe's test of step 3 (2026-12-18):** he played `directional-eyes-build-06` in MAME: "the eyes
look good". Not tested on the cabinet.

## Step 4: returning eyes by direction

**Tighe's decision (2026-12-18):** no look-ahead for the returning eyes "unless it is more
efficient to use the same code". It is not: the look-ahead is built on the Namco choice, while
the eyes are steered by Bally's code (`SYNTH`, `$BCBB`/`$BD15`). Planning them would need a second
planner. The eyes therefore show their current direction, through the same `GDIR` helper: eyes
never hold a plan.

### What the game does with returning eyes (runtime observation, 30,000 frames on build 06)

- Caught, the ghost first shows a score: `$6012` low bit set, written at `$AE3A` and the others.
- Then `$A51A` writes `$5C`, and `$6012` bit 4 + ghost is set. Color is `$0F`, and the
  direction byte follows the travel, into the house too.
- The same `$6012` bit is also set while a ghost waits in the pen. There it shows a body,
  written by the pen code (`$AD3D`, `$B0B7`, `$B4BF`, `$B89F`) followed by the color routine.
  The eyes become a body again the same way.

### Change (`specs/graphics/eyes_04.json`, `eyes_copy_04.asm`, `eyes_returning.asm`)

- **Selector:** a ghost whose `$6012` eyes bit is set and which shows a returning-eyes pattern
  gets the eyes for its direction:

  | Direction | Pattern |
  |---|---|
  | left | `$5C` |
  | right | `$E8` |
  | down | `$EC` |
  | up | `$F0` |

  - A ghost showing a caught score is still skipped. So is an eyes-flagged ghost showing
    anything else (waiting in the pen).
  - The selector keeps the same ticks.
- **Color routine:** a returning-eyes pattern keeps its direction. The old rule would have made
  `$E8` into `$48`. With color `$04` it becomes `$FC`, as 0030 did with `$5C`.
- **Table copy, during a game:** pattern `$5C` gets Tighe's left eyes (`ELEFT`). Attract keeps the
  original `$5C`.
- **Space:** 1,186 bytes at `$D176-$D617`; 2,424 bytes stay free at `$D618-$DF8F`.
- **Unchanged from step 3:** U9.

### Validation of `directional-eyes-build-07_2026-12-18_2311`

`python3 tools/mame/validate_eyes_display.py <build> --previous <build 06>`. Runtime
observations, MAME 0.276, headless: PASSED.

| Check | Result |
|---|---|
| Attract, 600 s, vs step 3 | sprite table identical in all 35,255 frames; screenshots identical |
| Returning-eyes frames | 3,762; all four directions shown |
| Eyes matching the current direction | 3,429 of 3,762. Every other frame was within the selector's 4-frame update after a turn (longest moving lag: 4 frames, across all ghosts and states) |
| Slot shown without its art, including `$5C` in games | 0 |
| Frightened ghost showing a body | 0 |
| Patterns shown | only known ones |
| AI suite | identical to step 3: plans 1,451/1,451, commits from plans 1,332/1,332, other paths 1,200; no missed interrupts; longest interrupt 8,368 cycles |

Not done: Tighe's MAME test of build 07, and no cabinet test.

**Tighe's test of step 4 (2026-12-18):** he played `directional-eyes-build-07` in MAME: "This is
awesome and so much better." Cabinet test planned for 2026-12-19.

## Step 5 (experiment): bodies and eyes on alternate frames

Request (Tighe, 2026-12-19, no prompt ID): his two new frames `body_no-eyes_frame-1.png` and
`body_no-eyes_frame-2.png` on the even frames of the 8-frame cycle, the returning eyes on the
odd frames, aligned in the bodies' eye holes; bodies in their own colors, eyes in white. He
expects flicker and may revert. Before building he approved mockup B: as drawn, the right eye
sat 1 pixel too far toward screen-right (3-5 pixels on the body); moved 1 pixel left it fits
with no overlap in every direction and both frames. The returning eyes share the moved eye.

**Proposal as built** (`specs/graphics/eyes_05.json`; sources `eyes_copy_05.asm`,
`eyes_returning.asm` unchanged from step 4, `eyes_flicker.asm`):

| Frame of 8 | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| Shown | body 1 `$D0` | eyes | body 1 | eyes | body 2 `$D4` | eyes | body 2 | eyes |

- Eyes: `$5C` left, `$E8` right, `$EC` down, `$F0` up, color `$0F`. Their direction is step 4's
  choice (the look-ahead plan, else the current direction).
- Frightened ghosts, returning eyes and caught scores show as in step 4. Ghosts in the house
  flicker like the others.
- Step 4's selector and color routine still choose each ghost's pattern and color. Those are
  now the logical values; a display step decides what the screen shows.

**Why a shadow** (runtime observation, build 07 in MAME, 20,000 frames of automatic play):

- the ghosts' pattern and color bytes are read back only inside the video interrupt, by step 4's
  code and by `$A5B2-$A610` (colors), and written inside it through WRITE `$BC66`;
- the main program writes them only in the 40-byte block copy at `$9491` (screen setup);
- the interrupt handler has one exit, the `RTI` at `$BBCB`, and its counter `$6002` is
  incremented once per interrupt at `$A074`.

So:

- **READ `$BC5B` and WRITE `$BC66`** (hooked): during a game the ghosts' pattern and color bytes
  live in `SHAD` (`$6240-$624F`); the game never sees what is displayed. Out of a game they
  behave as before.
- **Display step** at the interrupt's start (hook `$A03D`, in the vertical blank): writes what
  each ghost shows from `SHAD`. A table byte changed since the step last wrote it (`LAST`,
  `$6250-$625F`) was written directly, by the block copy, and is adopted. Writing at the end of
  the interrupt was rejected: the frame is already being drawn then, so a ghost could show
  half body and half eyes.
- **One frame later:** the game's pattern and color changes now reach the screen at the next
  interrupt, one frame later than in step 4.
- **`LOADED` (`$6261`):** set by the game's table copy, cleared by the attract copy. A game is
  flagged in progress (`$602B` bit 7) before its first table copy, while the borrowed slots hold
  title art (runtime observation). Until `LOADED` is set the step shows the original patterns
  in place of the borrowed slots: bodies `$54`/`$58` of the same wiggle frame, eyes `$5C`.
- **RAM** `$6240-$6261` is in the area found unused. Disassembly conclusion: the power-on RAM
  test clears `$6000-$63FF` (`CLR ,X+` at `$E0A1`), so the flags start at 0 on the board too.
- **Space:** 1,481 bytes at `$D176-$D73E`; 2,129 bytes stay free.

**Builds:**

| Build | Status |
|---|---|
| `directional-eyes-build-08_2026-12-19_1029` | Superseded. Failed: at a game start, the borrowed slots showed title art (66 frames) |
| `directional-eyes-build-09_2026-12-19_1038` | Superseded. Added `LOADED`; still showed step 4's body slots before loading (40 frames) |
| `directional-eyes-build-10_2026-12-19_1043` | **Current step 5** |

### Validation of `directional-eyes-build-10_2026-12-19_1043`

`python3 tools/mame/validate_eyes_display.py <build> --previous <build 07>`. Runtime
observations, MAME 0.276, headless: PASSED. In flicker mode the checker samples the table at the
end of the display step (`FEOUT`): MAME's frame end falls inside the step, after the frame was
drawn. Each ghost must show exactly what the rules give from its logical values.

| Check | Result |
|---|---|
| Flicker frames | 85,637 body and 85,624 eyes frames; 0 shown other than planned |
| Other ghost frames (frightened, eyes, scores, before loading) | 0 shown other than their logical values |
| Slot shown without its art | 0 |
| Moving lag of the eyes' direction | at most 3 frames |
| Plan uses | 2,091, none bad |
| AI suite | 0 mismatches; other paths 1,270 (step 4: 1,200); no missed interrupts; longest interrupt 9,166 of 14,915 cycles (step 4: 8,368) |
| Attract, 600 s, vs step 4 | sprites 0-3 and 8-31 identical in all 35,255 frames. The title Baby's sprites 4-7 differ in 19,991 frames, in timing (below) |

**Attract timing** (runtime observation): the READ and WRITE hooks add a few cycles to every
sprite-table access, which shifts the title Baby's flight. In a 14,000-frame comparison
every differing frame differed only in sprites 4-7, and most matched build 07 one to three
frames earlier or later. Steps 2-4 left attract identical. The screenshots differ only where
the title Baby is.

Not done: Tighe's MAME and cabinet tests. The flicker's look on a CRT can only be judged on
the cabinet. To revert, burn build 07 again; its sources are unchanged.

## Step 6 (experiment): eyes as separate sprites

Request (Tighe, 2026-12-19, no prompt ID): keep the flicker version (build 10, not yet seen on a
CRT; "stroby" on his 240 Hz computer monitor) and try separate sprites for the eyes, with
priority Pac-Man, ghost bodies, fruit, eyes. Told that the sprite number is both the drawing
priority and the order in which sprites drop past four on a line (TMS9928A data sheet), he
accepted Baby after the ghost bodies, so the game's own sprite numbers stay.

**Sprite order as built** (`specs/graphics/eyes_06.json`; sources `eyes_copy_05.asm`,
`eyes_returning.asm`, `eyes_sprites.asm`):

| Sprite | Shows |
|---|---|
| 0-3 | ghost bodies: Tighe's bodies without eyes (`$D0`/`$D4`, same wiggle frame) in their own colors; frightened, returning eyes and scores as in step 4 |
| 4 | Baby |
| 5-8 | fruit |
| 9-12 | the eyes of ghosts 0-3 (white, the direction step 4 chooses), at the body's position; none for a ghost without a body or with color 0 |
| 13 | end of the table |

**Runtime observations** (build 07 in MAME, 30,000 frames of automatic play):
- **Sprites used in a game:** the program writes only sprites 0-9: through WRITE, the 40-byte
  block copy at `$9491` (sprite 9 is always the end of the table), and the fruit's colors
  directly at `$81ED`, `$824E` and `$8259`.
- **Read back:** it reads back sprites 0-5.
- **End of the table:** it sometimes ends the table at sprite 4 or 5.
- **Collision flag:** never read. The chip's status is read only at the interrupt's start, where
  the value is discarded, and in the power-on wait.

**Design:**
- **Shadow:** step 5's shadow, widened to sprites 0-13 during a game.
- **Display step:** in the vertical blank it adopts direct writes, builds the table and writes
  all 56 bytes in one run. Every sprite reaches the screen one frame later than in step 4, all
  together.
- **End of the table:** where the game puts it at sprites 0-8, those sprites go below the screen
  (Y = `$C0`) instead, so the eyes stay visible.
- **Invisible sprites:** so does any of sprites 4-8 with color 0 (verified fact: the chip counts
  transparent sprites toward four on a line). The fruit waits invisibly on the maze screen, and
  in build 11 it hid every eye in its strip.
- **Register U:** the display step does not use it. Disassembly conclusion: the FIRQ handler
  (`$A01F-$A03C`) stores through `,U` and assumes U = `$6000`. Runtime observation, build 12: it
  wrote into the step's buffer and moved a ghost for a frame. Steps 2-5 only read through U.
- **Space:** 1,606 bytes at `$D176-$D7BB`; 2,004 bytes stay free.

**Builds:**

| Build | Status |
|---|---|
| `directional-eyes-build-11_2026-12-19_1136` | Superseded: invisible fruit sprites counted against the eyes |
| `directional-eyes-build-12_2026-12-19_1137` | Superseded: the FIRQ handler wrote into the display step's buffer (`U`) |
| `directional-eyes-build-13_2026-12-19_1140` | **Current step 6** |

### Validation of `directional-eyes-build-13_2026-12-19_1140`

`python3 tools/mame/validate_eyes_display.py <build> --previous <build 10>`. Runtime
observations, MAME 0.276, headless: PASSED.

| Check | Result |
|---|---|
| Sprites 0-13 vs the rules, every game frame (sampled at the display step's end) | 0 of 58,885 wrong |
| Eyes sprites shown | 24,033 sprite-frames; 3,185 lost some lines (28,477 lines in all) to four sprites before them on a line |
| Slot shown without its art; frightened ghost showing a body | 0; 0 |
| Moving lag of the direction; plan uses | at most 3 frames; 886, none bad |
| AI suite | 0 mismatches; other paths 1,182; no missed interrupts; longest interrupt 10,232 of 14,915 cycles |
| Attract, 600 s, vs step 5 | 164 of 35,255 frames differ, only in the title Baby's mouth frame |

**Display-step length** (runtime observation, 18,896 game interrupts): from the interrupt's entry
to the step's end it usually takes 3,000-3,750 cycles. The longest, 4,728, was a game's first
frame, which also reads the whole table.

The blanking time after the interrupt is about 3,990 cycles: 70 non-display lines of 57 cycles
(disassembly-free calculation from the TMS9928A line counts; not measured). The margin is
therefore small. Overrunning it would affect only the first lines drawn, a strip at one screen
edge, for that frame.

Not done: Tighe's MAME and cabinet tests.

### Step 6 fix: the fruit (build 14)

**Tighe's report (2026-12-19, MAME, build 13):** a vertical bar near the lower right energizer,
and the fruit never appears.

**Cause (disassembly conclusion, confirmed by runtime observation):**
- The fruit code sets a fruit pattern through WRITE (B = `$16` or `$1A`, via `$A016`). It then
  stores the color straight to the VDP data port (`STA <$00` at `$81ED`, `$824E`, `$8259`).
  That store relies on the VDP address WRITE leaves behind: the next table byte (sprite 5 or 6
  color).
- Build 13's WRITE sent sprites 0-13 only to the shadow and left the VDP address alone. The
  color then went to whatever address the VDP held, a bitmap byte (the bar). The fruit kept
  color 0, so the display step hid it.
- MAME, the same automatic play on builds 07 and 13: build 07 showed the fruit at Y `$58` in
  1,554 frames, build 13 in none. Build 13's shadow always held the fruit with color 0.
- Other direct accesses to the data port (`$959D`, `$95AD`, `$961D`, `$9635`, the 40-byte copy
  at `$9491`/`$949B` and the rest) set their own address first (disassembly conclusion).

**Fix:** the shadow path of WRITE also sets the VDP write address to the byte after the one
written, as the original leaves it. The direct color store then lands in the table, and the
display step's ADOPT copies it into the shadow at the next vertical blank. That costs about 12
cycles per shadowed write. The display step itself does not call WRITE.

**New checks:** the checker taps VRAM writes made from `$81E0-$8262`. It requires every one to
land in the sprite table, at least one to occur, and fruit to be seen in games.

**Validation of `directional-eyes-build-14_2026-12-19_1558`: PASSED** (MAME 0.276, headless).

| Check | Result |
|---|---|
| Fruit color stores | 27 in the table, 0 elsewhere |
| Game frames showing a fruit | 14,736 of 58,875 |
| Table as the rules give | 0 wrong of 58,875 |
| Eyes sprites shown / losing lines | 31,373 / 4,778 (15%; visible fruit now also counts on its lines) |
| Slot shown without its art | 0 |
| AI suite | 0 mismatches; 1,181 other paths (1,270 before); longest interrupt 10,340 of 14,915 cycles |
| Attract | sprite table as before apart from the title Baby's timing |

Build 13 is superseded. Not done: Tighe's MAME and cabinet tests of build 14.

## Step 7 (experiment): eyes and bodies trade priority on crowded strips

Request (Tighe, 2026-12-19, no prompt ID): "Can we do a build where when the are more than 4
sprites vertically (scanline) the eyes swap priority to they flicker?" Step 6 is kept for
build 14.

### Design (`specs/graphics/eyes_swap.asm`, `specs/graphics/eyes_07.json`)

- The sprite number sets both what is drawn on top and what is dropped past four on a line
  (verified fact, TMS9928A data sheet), so trading priority means trading places. Two orders:

  | Order | 0-3 | 4 | 5-8 | 9-12 | 13 |
  |---|---|---|---|---|---|
  | Even (step 6) | ghost bodies | Baby | fruit | eyes | end |
  | Swap | eyes | Baby | fruit | ghost bodies | end |

- After each table write, the display step checks the even order. If an eyes sprite on screen
  overlaps four or more sprites before it, the next frame counts as crowded. A crowded frame
  uses the swap order when the frame counter `$6002` is odd. On a crowded strip the eyes and
  the bodies are then dropped on alternate frames, instead of the eyes every frame.
- The overlap test is conservative: it can mark a frame crowded when no single line holds
  five. In that case the swap order drops nothing either. The only visible change is the
  drawing order where different sprites overlap.
- An eyes sprite over its own body changes nothing. Tighe's eye whites lie only in the body's
  holes: 0 overlapping pixels for both body frames and all four eye patterns, checked on
  build 14's patterns.
- Baby (4) and the fruit (5-8) stay in place in both orders. In the swap order Baby is dropped
  only with four eye sprites on its line, which means four ghosts, as in the even order.

### Direct writes

The table is no longer always in the shadow's order, so step 6's ADOPT, which compares the
table with what it wrote, cannot take every direct write any more. Sources found:

- Runtime observation (build 14, 40,000 frames, sprites 0-13 while the shadow is in use): the
  40-byte copy at `$949B` (10 copies), `$9829` (once), the fruit stores, and nothing else.
  `$981C-$982C` writes 4 bytes from `$98F9` (`64 84 0C 0A`, Baby at the center) to sprite 0.
  The step 6 records said only the copy and the fruit stores wrote directly; that was
  incomplete. ADOPT took the `$9829` write in step 6.
- Disassembly conclusion: only `$948A` and `$981C` load a sprite-table write address (`$5Bxx`)
  themselves. A search for immediate loads cannot exclude addresses computed at run time.

Handling:
- New hooks at `$948F` (the copy) and `$9821` (the 4-byte write): while the shadow is in use,
  these writes go to the shadow, and registers end as the original loop leaves them.
- ADOPT now covers sprites 4-8 only. Those are the same places in both orders, and the fruit's
  direct color stores land there.
- The checker counts direct writes to sprites 0-13 from any other code.

### Validation of `directional-eyes-build-15_2026-12-19_1618`: PASSED (MAME 0.276, headless)

| Check | Result |
|---|---|
| Table as the rules give (either order) | 0 wrong of 52,755 game frames |
| Order chosen as the rules give | 0 wrong (279 samples not checked: no sample on the frame before) |
| Crowding flag as the rules give | 0 wrong |
| Crowded frames / swap-order frames | 6,592 / 3,289 |
| Direct writes from other code | 0 |
| Fruit | shown in 19,974 frames; 31 color stores, all in the table |
| Lines lost, even order | eyes 37,054; fruit 2,040 |
| Lines lost, swap order | bodies 36,692; fruit 357 |
| Longest run of frames with one ghost's eyes losing lines | 2 (build 14, same checker: 183) |
| Slot shown without its art | 0 |
| AI suite | 0 mismatches; 1,154 other paths (1,181 before); longest interrupt 9,524 of 14,915 cycles |
| Attract, compared with build 14 | sprite table identical in all 35,255 frames |
| Interrupt start to the end of the table write | usually 2,500-3,500 cycles, 4,391 at most (2 frames above 4,000); blank about 3,990 (calculation) |

The two automatic plays differ (build 14's spent more time with frightened ghosts), so the raw
line counts are not directly comparable; the longest-run figure is.

The swap order flickers at 30 Hz on crowded strips. How that looks on a CRT is unknown.

Not done: Tighe's MAME and cabinet tests.

## Step 8 (experiment): crowded eyes take turns

Request (Tighe, 2026-12-19, no prompt ID), after seeing build 15 flicker the bodies: "I want the
eyes of the ghosts in the same scanline to alternate if possible rather than alternate the eyes
and body on one ghost." Also: "the direction they are looking needs to be properly associated
to the ghost they are on." Step 7 is kept for build 15.

### Design (`specs/graphics/eyes_rotate.asm`, `specs/graphics/eyes_08.json`)

- The order is step 6's: ghost bodies 0-3, Baby 4, fruit 5-8, eyes 9-12, end 13. Bodies, Baby
  and the fruit are never dropped because of an eyes sprite.
- The four eyes sprites rotate by one place each frame. Place 9 + i shows ghost (i + k) & 3,
  where k = `$6002` & 3. Where a line has room for some eyes but not all, the ones shown
  change from frame to frame. Where bodies, Baby and the fruit already fill a line, no eyes
  can show there in any order.
- Each eyes sprite moves as one 4-byte entry: its ghost's Y and X, the eyes pattern for that
  ghost's direction, and white. Only the sprite's place changes, not which ghost it belongs
  to. The checker builds each ghost's eyes from its own body and compares every byte.
- Step 7's hooks for direct writes are kept. The rotation does not need them, since the game
  never writes sprites 9-12. They are kept because they were validated.

### Validation of `directional-eyes-build-16_2026-12-19_1729`: PASSED (MAME 0.276, headless)

| Check | Result |
|---|---|
| Table as the rules give (rotation included) | 0 wrong of 54,795 game frames |
| Direct writes from other code | 0 |
| Lines lost by bodies | 0 |
| Lines lost by Baby | 100, each on a line holding four ghost bodies (the original order drops Baby there too) |
| Eyes lines lost | 78,965; of those, 55,059 on lines where bodies, Baby and fruit left room |
| Longest run of one ghost's eyes losing lines | 140 frames, on a line with no room for eyes |
| Longest such run where the line had room | 3 frames |
| Fruit | shown in 24,154 frames; color stores all in the table |
| Slot shown without its art | 0 |
| AI suite | 0 mismatches; 1,139 other paths (1,154 before); longest interrupt 9,643 of 14,915 cycles |
| Attract, compared with build 15 | sprite table identical in all 35,255 frames |
| Interrupt start to the end of the table write | usually 2,750-3,750 cycles, 4,374 at most (2 frames above 4,000); blank about 3,990 (calculation) |

The first run failed one check: it required Baby never to lose lines. That rule was wrong for
the original order, where four ghost bodies on Baby's line drop Baby. The check now requires
only that bodies never lose lines. The checker also now separates eyes lost for lack of room
from eyes lost while competing.

Not done: Tighe's MAME and cabinet tests.
