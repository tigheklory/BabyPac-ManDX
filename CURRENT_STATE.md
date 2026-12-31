# Current verified state

Updated 2026-12-16 (America/New_York).

| Acceptance item | Actual result |
|---|---|
| Repository root | `/home/tighe/projects/BabyPac-ManDX` |
| Git initialized | Standard `.git` metadata is operational on branch `main`; the obsolete `.git-local` workaround is not in use |
| GitHub repository/remote | Existing `origin` is `git@github.com:tigheklory/BabyPac-ManDX.git`; `main` tracks `origin/main`, so repository creation is no longer a blocker |
| Initial commit/push | Repository history through `473f1ec` is recorded on `origin/main`; no push is part of Prompt 0012 |
| ROM commit protection | `.gitignore` excludes original/reference/modified ROM areas and common binary/archive formats |
| Local Baby Pac-Man ROMs | Owner supplied `roms/babypac.zip`; all seven set-1 members verify in MAME |
| MAME | Native WSL MAME 0.276 verified; WSLg present |
| Original baseline | `babypac` completed a 5-second headless MAME run; no gameplay/fidelity claim |
| MC6809 assembler | LWTOOLS/LWASM 4.25 built and verified project-locally |
| MC6803 assembler | Candidate `crasm` identified; not installed because sudo is interactive |
| Ghidra | Local 12.0.4 with Temurin JDK 21.0.10 verified; MC6809 headless analysis and parallel decompilation operational |
| Python | 3.13.5 verified |
| Lua | MAME embedded Lua options verified; standalone Lua CLI absent |
| Git/GitHub CLI | Git 2.47.3 uses the normal repository; project-local `gh` 2.107.0 remains unauthenticated but is not required for local commits or use of the existing remote |
| MAME driver research | MAME 0.276 `byvid.cpp` communication implementation correlated with original ROM runtime traces |
| MPU/Vidiot protocol | Byte-latch handshake, PIA setup, `$F0/$A0` initialization, low-nibble encoding, fast command classes, and ring buffers verified for set 1 |
| Playfield event traffic | Rebounds -> `D0 A5`; energizers 2 and 3 -> identical `D1 A6 D1`; energizers 1/4 and saucers unresolved in tested state |
| Protocol tooling/evidence | Reusable MAME Lua tracer, temporary disassembly preparation, annotated excerpts, and ten bounded CSV captures committed |
| Vidiot decompilation | `make decompile-vidiot` preserves an incremental project; verified control-flow and `$835F` setup-dispatch recovery produce 115/115 C exports with zero failures, 13,966 executable bytes, 812 data bytes and 17,990 unclassified bytes |
| Ghost movement discovery | Four records at `$6015-$6024`, four inlined update blocks, shared movement helpers, direction encoding, timing fields and ten-byte maze-record access verified for set 1 |
| Normal ghost targeting | All four ghosts target the player/reference coordinate; ghosts 0-2 rotate different axis priorities and ghost 3 applies stronger reverse rejection; synthetic special-mode reference remains separated |
| Semantic ROM builds | `stock`, `classic_plus` and `dx` deterministically reproduce the set-1 U9-U12 image byte-for-byte; complete forward/reverse maps, per-byte provenance, difference reports and fixed-size replacement checks are operational |
| MC6809 relocation | Rastan-derived shift/layout logic now supports evidence-manifested variable replacement plus native branch, absolute, PCR, pointer/dispatch and fixed-vector repair; executable fixture matches independent LWASM assembly byte-for-byte |
| First original relocation | Experimental SAT write/read accessors are genuinely reordered within `$BC5B-$BC6E`; 197 references and one U10 checksum byte are automatically re-encoded, with complete maps/provenance and identical 1,331-frame stock/relocated MAME gameplay traces |
| 0019 acceptance | Accepted by Tighe for tested MAME behavior, with manual visual gameplay and audio working. The first-seen audio problem is no longer reproducible and its cause is unknown. Cabinet behavior is unverified |
| Variable-length original relocation | Experimental Prompt 0025 set expands `$8300` and contracts `$8423`, moving `$8302-$8422` by one byte. Five references, including two pointer-table entries, and one U9 checksum byte are repaired. Relocation alone is capture-identical in MAME; a 3-cycle timing change makes the WAV differ from stock. Tighe manually tested the ROM and confirmed that it works; cabinet behavior is unverified |
| Individual ghost colors | Experimental Prompt 0026 set makes Binky `$08`, Sly `$0A`, Pippy `$0D` and Dinky `$07` in every normal state. Seven bytes change (U9 and U10). A replayed 17,000-frame MAME game matches stock except for those colors. Sly shares Baby Pac-Man's color. Tighe's manual test is pending |
| Original ghost graphics | Prompt 0028 exported all seven Baby Pac-Man ghost patterns with stock and 0026 color previews to ignored artifacts, matched against MAME pixels. Pac-Man is also complete: 28 ghost frames from the verified `puckman` set |
| Ghost artwork build 01 | Experimental set with Tighe's two one-color body frames and the 0026 colors. Gameplay, audio and sprite data match 0026 in a replayed 17,000-frame MAME game; only the two patterns differ. Tighe's manual test is pending |
| Frightened ghost frames | Experimental `frightened-ghosts-build-02` shows Tighe's separate frightened art in pattern slots `$F4`/`$F8`. MAME replay, all three mazes, two players and attract mode passed. Tighe tested it successfully; it is the current visual baseline. A change in the order of some neighboring MPU messages remains an open cabinet check |
| Maze graphics | Prompt 0031 decodes all three mazes exactly from ROM. Editable mazes are in ignored artifacts. Graphics II bitmap with no shared tiles; pellet detection reads the picture |
| Maze artwork builds | Experimental `maze-artwork-build-02` has Tighe's maze 1 walls on top of `frightened-ghosts-build-02`, with the original hidden inner walls and light yellow dots and doors. Matches the drawing in MAME on all maze 1 levels; the replayed game is otherwise identical. Mazes 2 and 3 are original. Tighe's manual test is pending |
| Distribution | Tighe's artwork is tracked in `artwork/`. Builders rebuild from tracked sources plus the original archive. BPS patches for all eight builds are in `patches/`, verified against the original archive; `patches/apply_patch.py` needs only Python |
| Namco ghost AI | Experimental `namco-ai-build-01_2026-12-17_1008`: Pac-Man's four targets, direction choice and scatter/chase schedule in native MC6809 on `maze-artwork-build-02`. 1,081 MAME decisions match a reference that reproduces 1,433 original Pac-Man decisions; no missed interrupts. Frightened, eyes, house, tunnels and speeds stay Bally. Tighe's manual test and cabinet test are pending |
| Original relocation gate | Broad production reflow remains disabled. Evidence is complete only for `$BC5B-$BC6E` (0019) and `$8300-$8425` (0025) |
| Unresolved code found | `$9550` dispatches through a four-entry table at `$9554`; `$955C-$95C0` is code that the current Ghidra export lists as unclassified |
| Automated code/data discovery | Heuristic Code Finder compiled but was rejected after an isolated run selected the wrong platform, added verified data false positives and failed on 16-bit address overflow; persistent project unchanged |
| Hardware/One ROM | Initial evidence documents created; physical communication polarity/timing still needs cabinet measurement |
| Gameplay specification | Preserved in `GAME_DESIGN.md`; no gameplay implementation started |
| Prompt ledger | Tighe-supplied assignments 0000, 0001, 0007 through 0010, 0012 through 0015, 0017, 0019 through 0032 recorded, including superseded 0023, 0024, 0027 and 0029; other intervening IDs were not inferred |

## Material blockers

1. The `babypac2` U9 image is absent; set-2 comparison remains blocked. Set-1 ROMs
   now permit baseline, disassembly, rebuild, and protocol work.
2. Installing `crasm` and optionally standalone Lua still requires Tighe to run the
   documented sudo command or provide another writable tool path. Vidiot Ghidra work
   is no longer blocked.
3. One ROM consolidation needs high-resolution schematic net transcription and
   physical-board verification before any adapter wiring can be recommended.
4. Original-game prerequisites for individual energizers and the left/right saucers have
   not been established. Prompt 0026 reproduced earning all four energizers and the
   pinball-to-video return in MAME through scripted cabinet switches.
5. Physical cabinet polarity and handshake timing have not yet been captured; MAME
   runtime verification does not establish cabinet compatibility.
6. The `$BC5B-$BC6E` and `$8300-$8425` windows are evidence-complete and experimentally
   relocated, but broad production use remains blocked. Automatic short-branch promotion, direct-page
   ROM references and arbitrary computed targets remain unsupported.

## Not done

No production ROM profile was modified, no physical hardware was touched, no protocol
value was invented, no virtual MPU was implemented, and no gameplay change was
implemented. Prompt 0019 adds an isolated, generated original-ROM relocation experiment;
Tighe has since verified its gameplay and audio in MAME. Prompt 0025 adds a second
isolated experiment, which Tighe has also tested and confirmed. Prompt 0026 adds an
isolated visual experiment that still requires Tighe's manual test. None of these is a
cabinet-compatibility claim.

Prompt `0032` was subsequently supplied by Tighe and recorded above.

Prompt `0034`, appended 2026-12-17: `tools/mame/play_namco_diagnostic.sh` plays
`namco-ai-build-01_2026-12-17_1008` normally in MAME while `tools/mame/namco_live_trace.lua`
records the AI's actual MC6809 results; `tools/ai/analyze_namco_trace.py` checks a session.
Smoke tests only; Tighe's traced session and its analysis are pending, and the AI is unchanged.

Appended 2026-12-17: `namco-ai-build-02_2026-12-17_1401` is build 01's AI with the ghosts
assigned to Bally's release slots in Pac-Man's order (Binky, Pippy, Dinky, Sly). It was
validated in MAME and awaits Tighe's manual test.

Appended 2026-12-17: `maze-artwork-build-03_2026-12-17_1437` adds Tighe's maze 2 in Ms. Pac-Man-like
colors (medium red outer, dark yellow inner, white dots). `namco-ai-build-03_2026-12-17_1438` puts
the Pac-Man house-order AI on it. MAME-validated; awaiting Tighe's manual test.

Appended 2026-12-17: `maze-artwork-build-04_2026-12-17_1525` adds Tighe's maze 3 in its original
colors (mirrored from his right half). `namco-ai-build-04_2026-12-17_1525`, the house-order AI on
it, is the current build with all three of Tighe's mazes. Awaiting Tighe's manual test.

Appended 2026-12-17: **Cabinet test.** Tighe burned `namco-ai-build-04_2026-12-17_1525` to four
MBM27C64 EPROMs (U9-U12, each written and verified on a GQ-4x4 with the MBM2764 setting) and
tested them on his real Baby Pac-Man cabinet. His report: "it works 100%". This is the first
physical-hardware result for a DX build: Tighe's observed physical behavior, not an itemized test
log. MPU ROMs remain original.

Appended 2026-12-18: `maze-pack-build-03_2026-12-18_1134` packs the maze walls of `namco-ai-build-04`
and frees 3,610 bytes at `$D176-$DF8F`. It is identical to build 04 in every MAME check (VRAM on all
levels, replay, timing). Builds 01 and 02 of that series are superseded. Directional ghost eyes come
next, on top of it. Awaiting Tighe's test; `namco-ai-build-04` remains the cabinet-tested build.

Appended 2026-12-18: Tighe played `directional-eyes-build-01` in MAME (levels 1-3, fine).
`directional-eyes-build-02_2026-12-18_2103` shows his directional eyes on the ghost bodies, using
each ghost's current direction. It passed every MAME check. Awaiting Tighe's MAME test. Next steps:
Pac-Man look-ahead (step 3) and the returning eyes (step 4). Tighe will burn chips after the last
step; `namco-ai-build-04` remains the cabinet-tested build.

Appended 2026-12-18: Tighe approved step 2 in MAME. `directional-eyes-build-06_2026-12-18_2248` adds
Pac-Man's look-ahead: ghosts choose one tile before a corridor end and their eyes show the planned
turn. It passed every MAME check. Awaiting Tighe's MAME test. Next: the returning eyes (step 4).
Chips will be burned after the last step; `namco-ai-build-04` remains the cabinet-tested build.

Appended 2026-12-18: Tighe approved step 3 in MAME. `directional-eyes-build-07_2026-12-18_2311`
completes the directional eyes plan:
- bodies show the planned direction (Pac-Man look-ahead);
- returning eyes show their direction with Tighe's four drawings.
It passed every MAME check. Awaiting Tighe's MAME test, then the cabinet. All four chips (U9-U12)
differ from the cabinet build `namco-ai-build-04`, which remains the cabinet-tested build.

Appended 2026-12-19: Step 5, an experiment at Tighe's request: ghosts alternate every frame between
his no-eyes bodies and white directional eyes. `directional-eyes-build-10_2026-12-19_1043`
passed every MAME check. Its attract differs from build 07 only in the title Baby's timing.
Awaiting Tighe's MAME test. Build 07 stays the non-flicker version; to revert, use it.
`namco-ai-build-04` remains the cabinet-tested build.

Appended 2026-12-19: Step 6, an experiment: the eyes are separate sprites (bodies 0-3, Baby 4,
fruit 5-8, eyes 9-12), with no flicker. `directional-eyes-build-13_2026-12-19_1140` passed every
MAME check. Eyes drop out where four sprites share a line (about 13% of eyes-sprite frames in
automatic play). Awaiting Tighe's MAME test. Build 10 (flicker) and build 07 remain for comparison.

Appended 2026-12-19: Step 6 fixed. Build 13 never showed the fruit and wrote its color into the
bitmap (Tighe's bar near the lower right energizer). `directional-eyes-build-14_2026-12-19_1558`
fixes this and passed every MAME check, including new fruit checks. Build 13 is superseded.
Awaiting Tighe's MAME test of build 14.

Appended 2026-12-19: Step 7, an experiment: on crowded strips, the eyes and the bodies swap
priority on alternate frames, so both flicker instead of the eyes vanishing.
`directional-eyes-build-15_2026-12-19_1618` passed every MAME check. Build 14 (step 6) is kept.
Awaiting Tighe's MAME test.

Appended 2026-12-19: Step 8, an experiment: crowded ghosts' eyes take turns (the eyes sprites
rotate each frame); bodies are never dropped for eyes.
`directional-eyes-build-16_2026-12-19_1729` passed every MAME check. Builds 14 (step 6) and 15
(step 7) are kept. Awaiting Tighe's MAME test.

Appended 2026-12-19: `dx-build-02_2026-12-19_1757`: step 8's eyes, "PAC-MAN DX" title (Tighe's
DX in the N), and Easy mode (default): eating the fruit frightens the ghosts as an energizer
does. Passed its MAME checks. The Easy/Pro menu is not built yet (see
`docs/design/DX_BUILDS.md`). Awaiting Tighe's MAME test.

Appended 2026-12-19: `dx-build-03_2026-12-19_1813` adds the difficulty menu after Start
(SELECT DIFFICULTY, EASY/PRO, the lives Baby as marker; Up = Easy, Down = Pro, about 10 s then
Easy). Passed its MAME checks. Awaiting Tighe's MAME and cabinet tests.

Appended 2026-12-19: `dx-build-05_2026-12-19_1821` is the current DX build: the menu's Baby marker
starts between EASY and PRO and moves to the choice. Awaiting Tighe's MAME test.

Appended 2026-12-20: `dx-build-06_2026-12-20_1231` adds a ghost names attract screen (Binky,
Pippy, Dinky, Sly in a 2 × 2 grid, Baby below) after the yo-yo screen. Gameplay checks pass;
the attract comparison differs by design. Awaiting Tighe's MAME test.

Appended 2026-12-20: `dx-build-07_2026-12-20_1332` = dx-build-06 plus the maze-start energizer
hide with the interrupt masked (Tighe's stray energizer marks; the race is Bally's). Passed its
MAME checks. Awaiting Tighe's test.

Appended 2026-12-20: `dx-build-09_2026-12-20_1343` is the current DX build: dx-build-07 plus
VIDEO ONLY (escapes always closed, four energizers each maze) on a three-option menu (Pro
default, Up/Down, Right confirms). Passed its MAME checks. Awaiting Tighe's test.

Appended 2026-12-20: `dx-build-10_2026-12-20_1407` is the current DX build: dx-build-09 with
Video only's energizers held until the maze is drawn and, in Video only, the fruit following
the level. Passed its MAME checks. Awaiting Tighe's test.

Appended 2026-12-20: `dx-build-12_2026-12-20_1420` is the current DX build and Tighe's intended
release candidate: dx-build-10 plus VIDEO ONLY MODE on Video only's life-start screen and the
level number (1-255) at the maze's top right in one-player games. Passed its MAME checks.
Awaiting Tighe's test.

Appended 2026-12-20: `dx-build-13_2026-12-20_1439` is the current DX build (release candidate):
dx-build-12 plus the difficulty menu for two-player games (one setting per session) and Video
only energizers kept per player. Passed its MAME checks. Awaiting Tighe's test.

Appended 2026-12-20: `dx-build-14_2026-12-20_1450` ("Release Candidate 1.1 (Build #14)",
`3da546f`) = dx-build-13 with LEVEL redrawn on the life-start screen and blanked at game over.
Its validation and the collage `artifacts/pacman_dx_collage_rc.png` are in `docs/design/DX_BUILDS.md`.

Appended 2026-12-20: Tighe accepted `dx-build-14_2026-12-20_1450` ("Release Candidate 1.1
(Build #14)", `3da546f`) as the release. It is the current DX build.

Appended 2026-12-20: Tighe ran `dx-build-14_2026-12-20_1450` (v1.0) on his cabinet: "it runs
great!" It is now the cabinet-tested build.

Appended 2026-12-22: the sound patch (U29 only, built by `tools/sound/make_sound_rom.py` from the
owner's Baby Pac-Man and Pac-Man ROMs) is at `sound-build-20_2026-12-22_1738` (Pac-Man sounds)
and `sound-build-21_2026-12-22_1738` (hybrid: Ms. Pac-Man dots and ghost eaten, with `--hybrid`).
Details: `docs/design/SOUND_PATCH.md`. Awaiting Tighe's test.

Appended 2026-12-22: Tighe accepted `sound-build-20_2026-12-22_1738` (Pac-Man) and
`sound-build-26_2026-12-22_2047` (hybrid) as Baby Pac-Man DX Sound 1.0, released as
`Releases/BabyPacManDX-Sound-v1.0.zip` (the script; users build U29 from their own ROMs).

Appended 2026-12-22: Baby Pac-Man DX Sound 1.1 released: `sound-build-27_2026-12-22_2057`
(Pac-Man, with the returning-eyes sound) and `sound-build-26_2026-12-22_2047` (hybrid),
`Releases/BabyPacManDX-Sound-v1.1.zip`. It supersedes Sound 1.0 (tag `sound-v1.0`).

Appended 2026-12-22: test build `dx-font-build-01_2026-12-22_2329` = dx-build-14 with the Namco
8×8 font centred in Baby's 8×16 text cells (U12 only; built from the user's Pac-Man ROM by
`tools/graphics/apply_namco_font.py`, no committed patch). MAME checked; awaiting Tighe's test.

Appended 2026-12-23: Tighe cabinet-tested `dx-font-build-01` (U12) with `sound-build-27` (U29):
"everything works great!"

Appended 2026-12-29: two DX test builds, from dx-build-14. `dx-build-15_2026-12-29_1827` is the
menu version with PRO renamed NORMAL. `dx-build-17_2026-12-29_1828` is the stealth version: no
start-up menu; in attract, the joystick code Up Up Down Down Left Right Left Right opens the mode
menu (PUSH RIGHT TO SAVE); NORMAL after power-on; the saved mode lasts until power-off (the
Vidiot has no battery RAM). dx-build-16 is superseded. MAME checked; awaiting Tighe's tests.

Appended 2026-12-29: Pacscalator bug (a ghost rode down instead of Baby; in DX 1.0 too) fixed in
`dx-build-18_2026-12-29_1911` (menu version, NORMAL) and `dx-build-19_2026-12-29_1911` (stealth
version). They supersede dx-builds 15 and 17 for testing. With the Namco font and Sound 1.1:
`test-sets-02_2026-12-29_1918/`. MAME checked with a forced Pacscalator; awaiting Tighe's tests.

Appended 2026-12-30: DX 1.1 release candidate, waiting for Tighe's review:
`Releases/BabyPacManDX-v1.1.zip`, Menu version `dx-font-build-07_2026-12-30_1007` and Stealth
version `dx-font-build-08_2026-12-30_1007` (both with the Pacscalator fix and Tighe's font sheet
`specs/graphics/dx_font.png`). Not tagged; not cabinet-tested.

Appended 2026-12-30: Tighe accepted DX 1.1 for release after MAME testing ("1.1 version looks
great, let's release it"). Tag `v1.1`. Not yet cabinet-tested.

Appended 2026-12-30: Tighe tested the DX 1.2 stealth version in MAME (`dx-font-build-10_2026-12-30_1237`
= `dx-build-21_2026-12-30_1236` + his font sheet; test sets `test-sets-04_2026-12-30_1241`) and
accepted all the changes: "everything looks perfect!! I accept all the changes". Settings menu,
FAST speed, characters `< > / -` (draft glyphs, accepted as drawn). Not yet packaged as a release;
not cabinet-tested.

Appended 2026-12-30: DX 1.2 released (tag `v1.2`): `Releases/BabyPacManDX-v1.2.zip`, Menu version
`dx-font-build-07_2026-12-30_1007` (as 1.1), Stealth version `dx-font-build-10_2026-12-30_1237`
(settings menu). Release notes for 1.0-1.2: `Releases/RELEASE_NOTES.md`. Not cabinet-tested.

Appended 2026-12-31: Tighe approved the FLICKER / bitmap-eyes work and asked for version 1.3.
DX 1.3 = Menu `dx-font-build-07_2026-12-30_1007` (unchanged since 1.1) + Stealth
`dx-color-build-06_2026-12-31_1231` (dx-build-32 from `specs/graphics/dx_25.json`, then the
font sheet, then `maze_color_blocks_01` and `_02`). Released as `Releases/BabyPacManDX-v1.3.zip`
(SHA-256 `3cae9f4fcbfa017cf4d1e8b6b995d2749bc2c55f46eae50c0a97a61ff7dc3cb2`), local tag `v1.3`. MAME only so far: no cabinet test of 1.3.
