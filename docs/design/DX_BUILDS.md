# DX builds: title, Easy mode fruit, difficulty menu

Request (Tighe, 2026-12-19, no prompt ID): "add the fruit scared ghosts, the DX in the N and if
it is possible make the Fruit scaring ghosts be a "Easy" mode, if there is room make the player
select "Easy" or "Pro" mode at the start of the game after they press start there is a on screen
menu to select Easy or Hard. Use the tiny lives indicator baby pac as the selection indicator and
default to Easy and have the options centered with Easy on the top and Pro on the bottom. Have a
text height line of space between the options. Have "Select Difficulty" as the heading." Then:
"only make the selection screen if it can be done only editing the Vidiot 4 ROMs."

Base: `directional-eyes-build-16_2026-12-19_1729` (step 8 eyes). Spec:
`specs/graphics/dx_01.json`; sources add `title_dx.asm` and `fruit_fright.asm`.

## Title: "DX" in the N

- Tighe's `tighes-title.png` (working folder, local only) cuts "DX" out of the N in black: 21
  pixels, portrait columns 141-150, rows 127-131. The title checker passes it: palette colors
  only, two colors per 1×8 strip, nothing in the flying Baby's rows.
- Runtime observation: the logo is drawn at attract frame 1198 by `$E30C-$E330` (`LDA ,Y+` /
  `STA <$00`). The 21 pixels fall in 14 bitmap bytes read from ROM `$FE76-$FE9D`; no color
  byte changes. Readers of `$FE76-$FE9D` in 40,000 frames: `$E31F` and `$E040` (40 reads, the
  power-on ROM check; the build rewrites each chip's check byte).
- Result: the title screen captured from `dx-build-02` is pixel-identical to Tighe's picture
  (0 of 49,152 pixels differ).

## Easy mode: the fruit frightens the ghosts

Disassembly conclusions:
- `$AA06-$AA0C` compares Baby's position (`$6006`) with the maze record's fruit position (word
  at +`$1E`). If they match while the fruit shows (`$602A` bit 3), `$AA7C` sets `$602A` bit 2.
- The main program's `$81CA` handles bit 2: it clears bits 2-3 (`$81CE`), sends sound `$1A`,
  and shows the score.
- Energizers: `$A9C6-$AA02` branch to `$BBCC-$BBDA` (marks the energizer used, `$6047` += 4,
  erases it). Then `$BBF5-$BC55` frightens: clears `$6013`, `$6008 |= $8F`, sets the time `$600C`
  by level (`$C8`, `$96`, `$78`, `$64`, `$50`), turns ghosts not returning as eyes blue (`$FC22`),
  and plays sound `$16`.
- Earlier notes gave the time as `$604C`. The instruction is `STA $0C,U` (5-bit offset), so
  the time is `$600C`.

Change (`fruit_fright.asm`):
- A hook at `$81CE` sets a flag when the difficulty byte `$62D8` is 0 (Easy).
- A hook at `$A041`, after the eyes display step, runs a copy of `$BBF5-$BC55` on the next
  interrupt. The energizer's own part is not repeated, and the fruit's score is unchanged.
- The copy sets the time one higher. It runs before that frame's countdown (runtime
  observation: `$600C` counts down once per frame), and the energizer runs after it, so both
  last the same number of frames.
- Power-on clears `$62D8`, so Easy is the default. There is no menu yet.

Test tools:
- `tools/mame/fruit_fright_check.lua` records fruit eaten, frightenings and energizers.
- The 0026 automatic player has a new option, `BPDX_FRUIT`: while the fruit shows, it goes
  for it. Without the option, the player never ate a fruit in 60,000 frames.

Validation (MAME 0.276, headless):

| Check | `dx-build-02_2026-12-19_1757` |
|---|---|
| Fruit eaten (Baby exactly on the fruit) | 9, all level 1 |
| Frightening after each, within | 1 frame, 9 of 9; none without a fruit |
| Ghosts not returning as eyes: frightened and blue | all |
| Time after the frame | `$C8`, as the 28 energizers on level 1 |
| Pro (`$62D8` = 1, set by an emulator-only test script) | fruit eaten once, no frightening |
| Eyes display validator | PASSED: 0 wrong tables; AI suite 0 mismatches, longest interrupt 9,643 cycles; attract table as build 16 apart from 2 frames of the title Baby's mouth (timing) |

`dx-build-01_2026-12-19_1752` is superseded: its fruit frightening lasted 1 frame less.
Only level 1 fruit was eaten in the automatic runs. Not done: Tighe's MAME and cabinet tests.

## The difficulty menu: research (before building)

- The MPU starts a game with command `$F1` (disassembly conclusion). The Vidiot's main program
  takes MPU commands from its 128-byte incoming ring. At `$86AC`, commands `$D6` and up jump
  through the table at `$865A`: `$F1` reaches `$87F6`, which sets `$602B` bit 7 (game in
  progress), and `$F2` reaches `$880E` (sets bits 7 and 1; probably a second player,
  unconfirmed).
- The joystick is read by the Vidiot in its interrupt (`$A093`/`$A0E4`, PIA U7 port B,
  multiplexed by `$2000` bit 6) into `$603F`. Runtime observation (MAME): Up `$80`, Down
  `$40`, Left `$20`, Right `$10`.
- 1 Player Start and Coin do not reach the Vidiot's inputs (runtime observation), so the
  Vidiot cannot see a second press of Start. A press of Start would reach it only as an MPU
  command, and that is how the MPU adds a player.
- Not yet known:
  - whether the MPU tolerates the Vidiot holding back the game start for a few seconds;
  - how the Vidiot draws text (the message encoding);
  - where the lives icon comes from.

  A Vidiot-only menu looks possible, but these need checking first. How to confirm a choice
  is for Tighe to decide.

## The difficulty menu (`dx-build-03_2026-12-19_1813`)

**Controls (Tighe's choice, 2026-12-19):** "Up = Easy, Down = Pro". Each starts the game at
once. With neither, Easy starts after about 10 seconds.

**Design (`specs/graphics/difficulty_menu.asm`, `specs/graphics/dx_02.json`):**
- Command `$F1`'s table entry (`$8690`) points to `MENU`, which jumps to the game's own start
  at `$87F6` when done.
- `MENU` hides the sprites (sprite 0 Y = `$D0`) and clears the bitmap: colors to black,
  patterns to 0, 256 bytes at a time with the interrupt masked. The name table, sprite table and
  sprite patterns are not touched.
- The text is drawn with the game's text routine `$8CEF`: "SELECT DIFFICULTY" in color 6,
  "EASY" and "PRO" in color 15. EASY sits above PRO, with one blank text line above each option.
- The marker is the lives indicator's 8 Baby bytes (`$8ECE`), drawn 4 pixels lower so it is
  centred on the letters, in the lives' yellow.
- The menu then waits for the stick to be let go. Up sets Easy (`$62D8` = 0); Down sets Pro (1)
  and moves the marker. The choice shows for 30 frames before the game starts.
- Frames are counted with `$6002`. The menu enables the interrupt for its waits and restores
  CC afterwards (runtime observation: CC was `$81`, interrupt enabled, at the dispatcher).

**Watchdog.** MAME's `byvid.cpp` configures no watchdog for either CPU (inspectable
implementation, not proof of the hardware). The board's schematic has not been checked for one.

**Validation (MAME 0.276):**

| Check | Result |
|---|---|
| No input | Easy; the game started 621 frames after `$F1` |
| Down at frame 1150 | Pro; the game started at 1193 |
| Up at frame 1150 | Easy; the game started at 1193 |
| MPU commands after the menu | Same order as without the menu. `F9 F8 FB F3` were queued and handled at once; `C6 C5 CB` followed 167-168 frames later (169 without the menu). The MPU waited, and nothing timed out |
| Screens | The menu as designed; after it, PLAYER 1, USE JOYSTICK TO PLAY MAZE and the maze, as without the menu |
| Fruit (the automatic player's game, Easy) | 8 of 8 fruit eaten frightened the ghosts, with the same time as the 17 energizers |
| Eyes display validator | PASSED: 0 wrong tables; AI suite 0 mismatches, longest interrupt 8,665 cycles; attract sprite table identical to dx-build-02 in all frames |

Not tested:
- **Two players.** In the test, a second Start press during the menu produced no `$F2` in
  either build, so a 2-player start was not exercised.
- **Hardware.** Tighe's MAME and cabinet tests. On the cabinet, whether the real MPU and
  hardware accept a 10-second wait after Start.

## Marker between the options (`dx-build-05_2026-12-19_1821`)

**Request (Tighe, 2026-12-19):** "have baby in-between the two options before selecting, when
you press up he moves up to the easy option and down he moves down to the pro option."

**Change:**
- The marker starts at rows 140-147, centred between EASY and PRO (`$0F88`).
- Up moves it to EASY; Down moves it to PRO. When the time runs out it moves up to EASY. In
  each case the choice shows for 30 frames before the game starts.
- `dx-build-04_2026-12-19_1820` is superseded: it lost the marker's destination, because the
  drawing routine uses register Y.

**Validation (MAME 0.276):**
- **Menu, from screenshots:** the marker starts between the options and moves up on Up, down on
  Down, and up on timeout.
- **Difficulty set:** Up and no input gave Easy, Down gave Pro.
- **MPU commands:** as in dx-build-03.
- **Fruit check:** 6 of 6 fruit eaten frightened the ghosts.
- **Eyes display validator:** PASSED, with 0 wrong tables, AI suite 0 mismatches, and the
  attract table identical to dx-build-03.

**Checker correction.** In one of the 35 energizers, ghost 2 was eaten in the same frame (its
eyes flag went on). The check had counted it as "not frightened". It now leaves out ghosts that
became eyes during the frame.
