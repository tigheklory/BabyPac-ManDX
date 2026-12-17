# Prompt 0034 — Live ghost-AI trace during manual play

`BABY-PAC-MAN-DX-TIGHE-USE-ONLY-INCREMENTAL-NO-REUSED-UNIQUE-PROMT-ID-0034`

Tighe played `namco-ai-build-01_2026-12-17_1008` by hand. He saw Sly (yellow) behave
unusually aggressively, and Binky (red) often stay near his corner. Before the AI is changed,
this records what the MC6809 AI actually does while he plays. It supersedes the diagnostic
approach of Prompt 0033.

No AI change is part of this prompt.

## Playing a traced session

```sh
/home/tighe/projects/BabyPac-ManDX/tools/mame/play_namco_diagnostic.sh [--build NAME]
```

The default build is `namco-ai-build-01_2026-12-17_1008`. `--build` takes any Namco AI build
recorded in `BUILD_HISTORY.md`. `tools/ai/namco_build_info.py` supplies two things from the
repository's own records:
- the build's recorded archive hash;
- its ghost slots, read from the `G_*` symbols in the build's `namco_ai.lst`.

It also refuses a build whose listing does not place the traced routines at the tapped
addresses.

The launcher does the following:

1. Checks for MAME 0.276.
2. Checks that `babypac.zip` is the tested build (SHA-256 `abf024c8…b937e27`).
3. Creates a new folder:
   `artifacts/diagnostics/namco-live/namco-ai-build-01_2026-12-17_1008_<date>_<time>[_N]`.
   An existing folder is never reused.
4. Prints the folder.
5. Starts MAME in a normal window at normal speed, with sound and the usual controls and
   configuration. Only these options are added: `-autoboot_script` (the trace) and
   `-snapshot_directory`, so marker screenshots go into the session folder.
6. Prints the folder again when MAME closes.

`artifacts/` is ignored by Git. Any extra arguments are passed to MAME.

Keys during play:

| Key | Action |
|---|---|
| `U` | Mark something odd. Records a timestamped marker with the full game state and each ghost's last decision, and saves a screenshot in `snap/babypac/`. The terminal prints `marker N`. |
| `\` | Show or hide a text overlay (off at start): scatter or chase, phase time, pending reversals, each ghost's direction, tile and actual target, Sly's squared distance with retreat or chase, and the player's tile. |

**Key checks (runtime observation):**
- MAME 0.276 assigns neither `U` nor `\` to any UI function or to any Baby Pac-Man input.
- The trace script repeats this check at start against the live bindings, including any
  remaps in Tighe's own MAME configuration. Conflicts go into `session.json` and are printed.
- MAME reads keys from the host keyboard, so a key typed while the MAME window has focus
  counts. The smoke test saw stray markers for exactly this reason.
- Pressing F12 also writes into `snap/`, so screenshot numbers may then not equal marker
  numbers. Each marker event records its frame.

## What is recorded and how

All instrumentation is read-only. The trace writes no emulated memory, sets no inputs and
changes no speed. No production ROM is touched.

### AI instructions

The trace puts read taps on single opcode addresses of the 0032 AI (from `namco_ai.lst`).
A tap fires when the MC6809 fetches that opcode.

- **CURPC check (runtime observation):** each callback first checks that `CURPC` equals the
  tapped address. A dummy read of the next byte, as by an inherent instruction like `RTS`,
  is therefore ignored. In the smoke test, 1,621 tap reads became 1,206 matched executions.
- **What a match reads:** the registers and stack that the instruction is about to use.
  These are the AI's own results, not predictions.

| Address | Instruction | Recorded |
|---|---|---|
| `$AC38` | `NAMCO` entry | ghost (B); RAM state: player, all ghosts, phase, counter, flags, level, maze, current player |
| `$B8F1` | in `TARGET`, chase only | "chase phase" |
| `$B8FD` / `$B901` / `$B906` / `$B922` | each personality's branch | which branch ran |
| `$B90B` / `$B913` | Dinky | two-ahead point; Binky's tile |
| `$B92E` / `$B935` | Sly | player and Sly tiles; squared distance (D) |
| `$B93F` | Sly near | "retreat (d2 < 64)" |
| `$B941` | `TSCAT` | scatter table used |
| `$AC41` | after `JSR TARGET` | the target (A, B) |
| `$AC50` / `$AC57` | in `NAMCO` | excluded reversal; ghost tile |
| `$B474` / `$B482` / `$B490` / `$B493` / `$B498` | `CHOOSE` loop | each direction; reversal skip; next node (0 = wall); next tile; squared distance; whether it became best |
| `$B176` | dead end | second pass allowing the reversal |
| `$B17B` | `NDONE` | chosen node and direction |
| `$AD21` | `REVERSE` | a pending reversal applied |
| `$B9AF` / `$B9E4` | `FRAME` | schedule restart (with the state it discarded); phase change |
| `$B995` | `FRAME` entry | the maze game ran this frame |
| `$B05F` | `SYNTH` | an eyes-return step; ghost from the return address |

### Commits

Write taps on `$6015-$6024` see the commit code store the chosen move. A decision is written
out once its node is committed.

- **Commit delay (runtime observation):** Bally's commit code often refuses a turn and the AI
  runs again the next frame. These first passes are recorded as "superseded before commit".
- In the smoke test none of these repeats chose differently.

### Every frame

- Game RAM fields.
- The ghosts' sprite colors from the sprite attribute table.
- The joystick.
- Whether the maze game ran.

### Events on change

- Level, maze and current player.
- Frightened mask (`$6008`) and `$6012`.
- Phase.
- Each ghost's color and in-house state.
- Joystick.
- Play paused or resumed.

Current player is bit 0 of `$602B`. This is a disassembly conclusion: `$94DA` selects the
`$6068` or `$6090` player block with it.

### Files in each session folder

All are append-only while MAME runs:

| File | Contents |
|---|---|
| `launch.txt` | build, ROM hash, MAME version, commit, start and end time |
| `session.json` | key checks, counts, status `closed` after a clean exit |
| `events.jsonl` | decisions and events |
| `frames.csv` | one row per frame |
| `snap/` | marker screenshots |

- **Flushing:** files are flushed every 60 frames and at every marker, so a crash loses at
  most a second.
- **Size:** about 12 MB of events and 24 MB of frames per hour of play (measured from a 267 s run).

## Analysing a session

```sh
python3 tools/ai/analyze_namco_trace.py artifacts/diagnostics/namco-live/<session>
```

The analyzer writes `analysis.json` and `analysis.md` beside the raw files and never
changes them.

**What is compared:**
- *Actual:* the MC6809 values from the taps.
- *Intended:* recomputed from the RAM captured when each decision started. Tiles use the
  documented conversion. Targets use the verified 0032 reference in `tools/ai/baby_namco.py`.
  The choice uses Namco's rule.

**What it checks:**

1. **Personality and color:**
   - Each ghost's chase branch is its own and never another's.
   - Scatter uses only the table.
   - The ghost's color at each decision is its assigned color.
2. **Binky:** every chase target equals the player's tile.
3. **Sly:**
   - The MC6809 squared distance equals the one from RAM.
   - The retreat runs exactly when it is below 64.
   - Decisions between 36 and 100 are listed.
4. **Coordinates:**
   - Every distance and next tile is recomputed.
   - Each actor's direction byte is checked against its sprite's motion. An inversion shows
     as mostly opposite motion.
   - The joystick is checked against the player's direction.
5. **Scheduler:**
   - The counter advances one per unfrightened play frame.
   - Phase changes happen at the level's limits.
   - Each restart is classified as game start, level start, player put back at start, or
     **UNEXPECTED: play resumed in place**.
6. **Average distances:** how far Binky and Sly stay from the player and from their own
   corners, in scatter and in chase.
7. **Markers:** each marker gets the game state and every decision in the preceding 8 s
   (`--window`). The verdict is either "every decision follows the Namco rules as
   implemented", meaning it is a legitimate consequence of the rules, or the list of
   implementation differences.

`tests/test_namco_trace.py` checks the analyzer on synthetic traces. It must report a wrong
choice, a wrong target, a borrowed personality, a wrong Sly distance and an inverted
direction byte, and must accept a correct decision and the later-direction tie rule.

## Smoke test (2026-12-17)

These runs show that the instrumentation works. They do not show that the AI behaves
correctly.

All runs used the launcher. Test-only parts:
- The trace root was moved to the scratch folder (`BPDX_TRACE_ROOT`).
- `BPDX_TEST_DRIVER` loaded the 0026 automatic player and called the marker and overlay
  functions at set frames.

Tighe's sessions use neither.

| Run | Result |
|---|---|
| Windowed, normal speed, sound, 6,600 frames | 100% speed for 109 s; 236 decisions; trace closed and flushed |
| Headless, 16,000 frames | 625 decisions, 6 restarts, 3 phase changes; analyzer found 0 implementation differences |
| Windowed, normal speed, 4,400 frames, overlay on for 600 frames | 100% speed; no Lua errors; 2 marker screenshots |

**ROM and hash:** the intended ROM loaded and the hash matched. MAME's checksum warnings
are expected for a modified set.

**Results from the 16,000-frame run (runtime observation):**
- **Colors:** Binky was medium red, Sly dark yellow, Pippy magenta and Dinky cyan at every
  decision.
- **Binky:** all 145 chase targets were the player's tile.
- **Sly:** 55 chase decisions, 6 of them retreats. The threshold behaved as designed.
- **Direction bytes:** agreed with sprite motion 98–99.5% for ghosts and 88% for the player.
  `$6004` changes to the next turn before the sprite turns, which explains the player's lower
  figure. No inversion.
- **All six restarts:** the game start or the player put back at the start.

**Two observations from the smoke runs:**
- **Stray markers:** the first windowed run had four markers that the test did not send.
  A later windowed probe showed MAME reporting a held Left Shift from the host keyboard, and
  headless runs showed none. The markers were keys reaching the focused MAME window, so a
  stray key in Tighe's session would also be recorded as a marker.
- **Overlay not seen:** the WSLg desktop could not be captured. The overlay drawing code ran
  for 600 frames without error, but nobody has seen it on screen yet.

## Open questions for Tighe's session

These are hypotheses that the trace can settle, not conclusions:

- **Binky near his corner:**
  - Is it scatter time after frequent restarts?
  - Each restart begins with 7 s of scatter (5 s from level 5), which sends Binky towards
    (21, −3).
- **Sly aggressive:**
  - Is it chase from far away, the retreat corner (0, 28) lying where Baby Pac-Man is, or
    something not yet known?
- **Identity mix-up:** is the yellow ghost ever running another personality's branch, or the
  red one Sly's? The color check answers this directly.

The Prompt 0030 MPU message-order issue remains a cabinet concern. Nothing here was tested on
a cabinet, and Tighe's manual session has not yet been recorded.

## Follow-up: Pac-Man house order (`namco-ai-build-02_2026-12-17_1401`)

Tighe's first traced session (`…_2026-12-17_134911`, 62 s, 3 markers) found no implementation
differences. Tighe judged Binky correct: to the upper-right corner in scatter, then after Baby
Pac-Man.

**What he noticed:** the ghosts leave the house in a different order from Pac-Man.
- The trace showed Binky, Sly, Pippy, Dinky, about 1.6 s apart.
- The unmodified original ROM in MAME releases the slots in the same order.

He asked for Pac-Man's order: Blinky, Pinky, Inky, Clyde.

**Bally's release chain** (disassembly conclusion):

| Slot | Released when | Code |
|---|---|---|
| 0 | at the start of a life or level | `$BBFA` sets `$6008` bit `$80` |
| 1 | when the video counter's low six bits are all set, within 64 frames | `$AE65`, bit `$40` |
| 2 | after slot 1; slides to the house center, then waits for the low five bits | `$B243`, bit `$20` |
| 3 | after slot 2, in the same way | `$B62B`, bit `$10` |

There are no dot counters.

**The change:** instead of rewriting this chain, build 02 gives the slots the personalities in
Pac-Man's order. Bally's release code is untouched.

| Slot | Ghost | Personality | Color | Scatter corner |
|---|---|---|---|---|
| 0 | Binky | Blinky | medium red `$08` | (21, −3) |
| 1 | Pippy | Pinky | magenta `$0D` | (2, −3) |
| 2 | Dinky | Inky | cyan `$07` | (23, 28) |
| 3 | Sly | Clyde | dark yellow `$0A` | (0, 28) |

**How it was built:**
- **Slot symbols:** the AI source now takes them from the spec. `specs/ai/0032_namco_ai.json`
  gives Prompt 0032's slots, and rebuilding it reproduces `namco-ai-build-01` exactly (status
  "unchanged").
- **New spec:** `specs/ai/0034_namco_house_order.json` gives the slots above.
- **Colors:** the nine 0026 color operands are regenerated for the new slots.
- **Bytes changed from build 01:**
  - the nine color operands
  - the scatter table
  - the three personality compares
  - Sly's position operand and his retreat slot
  - one ROM checksum byte

  AI code addresses are unchanged.
- **Command:** `make namco-house-order-rom`.
- **Hashes:** video image `0778f8a1…`, MAME archive `532a401d…`.
- **Patches:** in `patches/namco-ai-build-02_2026-12-17_1401/`.

**Checks:**
- **Nine-game MAME validation** (`tools/ai/validate_namco_build.py` with the build's slots):
  - 1,177 decisions match the reference and none mismatch.
  - No missed interrupts.
  - The longest interrupt was 9,205 of 14,915 cycles.
- **Headless trace of 16,000 frames** through the launcher (automatic player, test only):
  - Every restart released Binky, Pippy, Dinky, Sly in that order.
  - Each ghost had its own color at every decision.
  - The analyzer found 0 implementation differences.

**What still differs from Pac-Man:**
- **Timing:** Bally releases by the video counter about 1.6 s apart. Pac-Man uses
  per-ghost dot counters (level 1: Pinky 0, Inky 30, Clyde 60), a no-eating timer and a
  counter after a lost life. These are the commonly documented values; they have not yet been
  read from the Pac-Man program. Sly therefore still comes out about 4 s after the restart,
  not after 60 dots.
- **Sides of the house (runtime observation):** Dinky starts on the right (column 14) and Sly on
  the left (column 9). In Pac-Man, Inky is on the left and Clyde on the right.

Tighe has not played this build yet, and it has not been tested on a cabinet.
