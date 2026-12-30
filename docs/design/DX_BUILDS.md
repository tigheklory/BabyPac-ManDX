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

## Ghost names attract screen (`dx-build-06_2026-12-20_1231`)

**Request (Tighe, 2026-12-19/20, no prompt ID):** an extra attract screen with the ghost names,
modeled on Pac-Man's but with his names, only the names and the high score, the ghosts in a
2 × 2 grid to stay within the sprite limit, in the existing attract cycle. After the mockup
(`artifacts/ghost_names_mockup.png`, local only): "add baby centered below the ghosts and above
the credit and game over lines with 'BABY' under baby." Tighe confirmed the real screen uses
the in-game ghost sprites.

**How the attract cycle works (disassembly conclusion):**
- `$82DD-$82F4` picks the screen when the time `$6034` runs out. `$6039` (0-4, above 4 means 0)
  indexes the routine table `$835F`: top eight `$83EB`, title `$8369`, yo-yo `$847A`, and the
  pinball pages `$844B` twice. A routine increments `$6039` and returns the screen time in A
  (`$4B` for the static screens). Then `JSR $90AC` copies the sprite patterns and resets the
  name table.
- `$844B` shows the second pinball page only when A (index × 2) is 8.
- A credit while no game runs (`$8908-$8911`) jumps to the first pinball page: `$6039` = 3,
  unless it is 4 (that page is showing).
- `$8426` draws every screen's frame (HIGH SCORE, score, CREDIT/GAME OVER, copyright) and parks
  sprites 0-8 at Y `$CF`.
- `$82F7` (the yo-yo animation) runs while `$6039 & 3` is 3, and `$82B4` (title animation
  state) while it is 1. With the new values the yo-yo animation runs on the same screen as
  before. `$82B4`'s test now also matches the first pinball page instead of the second; on
  both, the title's animation state is 0 (the title routine leaves it at 0 when it finishes), so it
  does nothing there.
- Outside a game the table copy gives slots `$D0-$F0` the title art (eyes_copy_05.asm), so the
  in-game ghost patterns must be written after the copy that follows the names routine.

**Change (`specs/graphics/ghost_names.asm`, spec `dx_03.json`, `make dx-names-rom`):**
- New order: top eight, title, yo-yo, **names**, pinball page 1, pinball page 2.
- Hooks: `$82DE` (table pointer → a six-entry table), `$82E4` (last index 4 → 5), `$82F1`
  (`JSR $90AC` → `JSR NPOST`, which calls `$90AC` first), `$890C`/`$8910` (credit jump: test 5,
  set 4, so a credit still shows the first pinball page). Two stubs give `$844B` the A values
  it had for its two pages.
- The names routine calls `$8426`, then draws BINKY (8), PIPPY (13), DINKY (7), SLY (10) and
  BABY (10) with the game's text routine `$8CEF`, and returns `$4B` like the other screens.
- NPOST, on the names screen only, writes ETAB (the in-game patterns `$D0-$F0`) to VRAM and
  then sprites 0-8: eyes `$E8` (looking right, white) as sprites 0-3 over bodies `$D0` as 4-7,
  and Baby `$0C` (color `$0A`) as 8. Each column holds two ghosts, 4 sprites per display line.
- U is never changed (the fast interrupt needs `$6000`). 210 bytes of free space used; 1,179
  bytes remain.

**Validation (MAME 0.276, runtime observations):**
- **Screen:** matches the mockup with the in-game sprites, Baby and BABY centred below.
- **Timing:** 600 attract frames (about 10 s) on the names screen, the same as the other static
  screens. Every capture of it (every 10 frames) is identical, so nothing rewrites its patterns
  or sprites meanwhile.
- **Other screens:** frames 600-2470 (top eight, title, yo-yo) are identical to dx-build-05.
  Later screens are identical after the 610-frame shift, apart from the yo-yo's swing, whose
  phase follows the frame counter, and screen-change frames.
- **Credit:** a coin during the top eight, the names screen or the first pinball page shows the
  first pinball page, as before.
- **Eyes display validator** (`--previous dx-build-05`): every gameplay check passed (0 wrong
  sprite tables of 52,874, fruit shown, AI suite 0 mismatches, interrupt max 8,665 cycles). The
  report says FAILED because of one attract check: the sprite table must match the previous
  build frame for frame. It does up to frame 2,472, where the names screen starts; from there
  it differs by design.
- **Checker correction.** The first run also counted 104 play frames of "slot shown without
  art". All were the first 15 frames of later games: sprites 0-3 still held the names screen's
  `$E8`, parked at Y `$CF`, before the game's first table copy loaded the slots (runtime
  observation, sprite table logged each frame). The check for sprites 0-3 now counts only
  sprites on screen, like the eyes-sprite check; it then found none.

Not tested: Tighe's MAME and cabinet tests.

## Stray energizer marks (`dx-build-07_2026-12-20_1332`)

**Report (Tighe, 2026-12-20):** "a portion of the enegizer slot graphics might end up on the
maze", at the upper right and lower right energizer locations, in MAME and on real hardware.
His screenshot showed light yellow pixels at screen x 198-199, y 92-93 and 98-99.

**Cause (runtime observations unless marked):**
- Each energizer cell holds Bally's inverted energizer: the maze bitmap gives the cell `$C3`,
  `$81` (and zeros) on the lines the energizer uses. Colour `$1F` shows it (clear bits white),
  `$11` hides it. Those bytes are the same in the original ROMs.
- The maze draw first gives those lines the maze colour (`$B1` in maze 1; Bally's maze has
  `$F1`), which shows the set bits as small corner marks. Tighe's pixels are exactly those bits
  in colour `$B`. They match the inner corners of the pinball screen's energizer boxes, which is
  why they looked like box graphics.
- Right after the colours, `$935C-$9367` hides all four energizers through `$A01C` (`$BEE8`)
  with the interrupt enabled (disassembly conclusion). `$BEEA` sets the VDP address with two
  control-port writes, then writes the colours. In 12,000 frames every other caller (the
  blink, an eaten energizer) ran with the interrupt masked; only these four calls did not.
- The video interrupt reads the VDP status and writes VDP registers. A test-only status read
  between the two address writes of the first hide left exactly Tighe's marks at the upper
  right energizer. An interrupt landing there is rare, so the marks appear only sometimes.
- The race is in Bally's code; the original ROMs have it too (white marks there).

**Fix (`specs/graphics/energizer_hide_fix.asm`, spec `dx_04.json`, `make dx-fix-rom`):** the same
four calls with the interrupt masked (`$935C` → a 15-byte routine). The interrupt waits at
most about 600 cycles; the maze draw itself masks it for 3,376 cycles per band.

**Validation (MAME 0.276):**
- All 16 maze-start hides in 12,000 frames ran with the interrupt masked.
- Eyes display validator against dx-build-06: PASSED, including the attract sprite table
  identical frame for frame; AI suite 0 mismatches; interrupt max 8,665 cycles.
- Unit tests OK. Not tested by Tighe yet.

## VIDEO ONLY mode and a three-option menu (`dx-build-09_2026-12-20_1343`)

**Request (Tighe, 2026-12-20, no prompt ID):** a third mode, "VIDEO ONLY", "which keeps the gates
to the pinball closed all the time and all 4 energizers are populated when each maze starts
just like pac-man does. The Eazy and Pro modes should not me changed. The selection should be
EASY / PRO / VIDEO ONLY with Pro the default setting pressing up or down selects with the same
count down and pressing right locks in the choice."

**Interpretation:** the "gates to the pinball" are the maze's escape routes (the doors at the
bottom of the maze). Nothing on the playfield changes; the MPU's ROMs and commands are as before.
In VIDEO ONLY the fruit does not frighten the ghosts (only Easy does).

**How the game handles escapes and energizers** (disassembly conclusions; runtime: a MAME
write trace of `$602C` and `$6042`):
- `$602C` bits 0/1: right/left escape open. The maze draw erases a door only when its bit is
  set (`$93C8-$93D9`); Baby leaves through an escape only when its bit is set (`$A7AD`,
  `$A7D1`).
- The MPU opens them with a command (`$86FC-$8720`, stored at `$8715`) at each maze start
  (`$0B`) and closes them after a pinball return (`$08`). The next-maze setup opens both when
  neither is open (`$92AF-$92B8`).
- `$6042`: bits 4-7 energizers shown, 0-3 still to be eaten. They are earned only in pinball
  (MPU command, `$8725-$8735`). A lost life clears them (`$9075`); every life starts through
  `$8836` (which clears them again); a new maze restores the saved value (`$92D1`).
- After the last life, `$9803-$9808` (an MPU command) goes to initials entry in every mode.

**Change** (`video_only.asm`, `difficulty_menu3.asm`, spec `dx_05.json`, `make dx-video-rom`):
- Menu: EASY, PRO, VIDEO ONLY in one column (x 56, cell rows 104/136/168), heading above. The
  Baby marker starts at PRO. Each new Up or Down press moves it one option; Right, or the end
  of the 600-frame countdown (from when the menu appears), starts the game with the option
  shown, after showing it for 30 frames. A stick held from before the menu does nothing.
- DIFF (`$62D8`): 0 Easy, 1 Pro, 2 Video only.
- Video only: the escape bits are cleared before they are stored at `$8715` and `$92B8`.
  All four energizers at the game's first life (`$8836`, with the menu's flag VFRESH `$62DD`)
  and at each new maze (`$92D1`). A lost life does not clear them (`$9075`), so the maze keeps
  the ones not yet eaten, as in Pac-Man. Easy and Pro run the original instructions.

**Validation (MAME 0.276):**
- **Menu:** no input → Pro; Up → Easy; Down → Video only; Down then Right → Video only at
  once (193 frames after `$F1` instead of 652); Up twice stays at Easy; Down three times stops
  at Video only; Down held from before the menu does nothing. Screenshots as intended.
- **Video only, automatic player, 60,000 frames (5 games):** the doors stayed drawn and the
  escape bits were never set (only by the power-on RAM test); Baby never entered pinball. Each
  game's first life and level 2 started with `$FF`; after each lost life the remaining
  energizers stayed. Each game ended with initials entry, as in Pro.
- **Eyes display validator** against dx-build-07 (its automatic player now plays Pro, the new
  default): PASSED, attract identical frame for frame, AI suite 0 mismatches, interrupt max
  9,628 cycles (8,665 in the Easy runs; build 16, Pro-equivalent, had 9,643).
- **A first build without the `$92B8` mask** let the new maze on level 2 open the escapes, and
  Baby escaped into pinball. Fixed before this build.
- **Build numbers:** `dx-build-08_2026-12-20_1338` (refilled energizers after a lost life) and
  `dx-build-08_2026-12-20_1341` (without the `$92B8` mask) are superseded. Andy deleted the
  1338 output directory by mistake; its patches and history row remain, and the builder then
  reused the number 08 for 1341.
- Not tested: two players (each player's energizers in Video only), Easy's fruit check on
  this build, Tighe's MAME and cabinet tests.

## VIDEO ONLY: energizers wait for the maze; fruit follows the level (`dx-build-10_2026-12-20_1407`)

**Requests (Tighe, 2026-12-20, no prompt ID), after playing dx-build-09:**
- "in video only mode the enegrizers flash on the Player 1 USE JOYSTICK TO PLAY MAZE. That
  doesn't happen when playing the other modes." (with screenshots)
- "in the Video only mode that the fruit level advance with each level if possible. So Level 1
  is Cherry, and 2nd maze is Strawberry etc." Only in Video only, and only if the Vidiot ROMs
  alone suffice.

**Cause of the flashing:** every life starts at `$8836`, before the PLAYER 1 screen, and the blink
(`$BB5F-$BB6E`, every 16 frames) colours the energizer cells of whatever screen is shown from
`$6042`. Easy and Pro have `$6042` = 0 there; dx-build-09 had set Video only's energizers at
`$8836`.

**The fruit index** (disassembly conclusions): `$603A`, 0 = no fruit (`$81BA`), 1-8 the fruits
(tables indexed by index × 4 at `$81D8`, `$823C`), capped at 8 (`$86D3`). It is loaded from the
player's record at every life start (`$94E9-$9504`) and advanced by the MPU's `$C5` command
(`$86CF-$86D9`), sent at each maze start (runtime: 0 → 1 at the first maze) and for the
pinball side lanes ("ADVANCE FRUITS & TUNNEL BY LIGHTING SIDE LANES").

**Change** (`video_only2.asm` replaces `video_only.asm`; spec `dx_06.json`, `make dx-video2-rom`):
- Video only's energizers are kept in VSAVE (`$62DE`) and put into `$6042` at `$93C8`, right
  after the maze walls are drawn; `$6042` is 0 until then, as in the other modes. A lost life
  still keeps the energizers not yet eaten; a new game and a new maze still get all four.
- In Video only both fruit stores (`$9501` after the record load, `$86D9` for `$C5`) give the
  level, capped at 8. Easy and Pro run the original instructions.

**Validation (MAME 0.276):**
- **PLAYER 1 screen:** in 247 captures (every 10 frames, 16,000 frames of automatic Video only
  play) no energizer cell was lit; `$6042` stayed 0 from each life start to its maze draw.
- **Lost life:** `$99` saved at the death, `$99` put in at the next maze draw.
- **Fruit** (test-only level start, automatic player): level 1 index 1 (the cherry), level 2
  index 2 (patterns `$98`/`$9C`), level 5 index 5 (`$B0`), level 8 index 8 (`$C8`), level 9
  index 8. No fruit appeared in the level 3 run.
- **Eyes display validator** against dx-build-09: PASSED, attract identical, AI suite 0
  mismatches, interrupt max 9,628 cycles. Unit tests OK.
- Not tested: two players; Tighe's tests.

## VIDEO ONLY MODE line and the level number (`dx-build-12_2026-12-20_1420`)

**Requests (Tighe, 2026-12-20, no prompt ID), after playing dx-build-10:** "on the video only mode
we should not have 'USE ESCAPES TO PLAY PIN' it should instead say 'VIDEO ONLY MODE'"; and "It
would be cool if the upper right when playing a maze said the level number where there is
black space make sure it can handle up to Level 255". He considers the DX build a release
candidate once this is done.

**Evidence (disassembly conclusions):**
- The life-start screen draws USE ESCAPES TO PLAY PIN at `$889A-$88A3` (X `$17E0`, Y `$8E1D`,
  color 7).
- The game's level `$6039` runs 1-16, then 13-16 again (`$92A0-$92AA`), so it cannot show 255.
- In two-player games the top right holds 2UP (`$9189`: `$0400`) and player 2's score;
  `$602B` bit 1 marks a two-player game (`$880E`).

**Change** (`video_only3.asm` replaces `video_only2.asm`; spec `dx_07.json`,
`make dx-level-rom`):
- Video only: `$889D` points the line at VIDEO ONLY MODE (`$13E0`, x 32-151, the original
  line's centre), same color. Easy and Pro keep USE ESCAPES TO PLAY PIN.
- Every mode, one-player games: LEVELN (`$62E0`) is 1 when a game starts and +1 at each new
  maze, held at 255. The maze draw (`$93C8`) shows LEVEL (color 6) at x 152-191 on the top line
  (`$0400`, where 2UP goes) and the number in white below it, right-aligned (`$0210`), without
  leading zeros.
- `dx-build-11_2026-12-20_1419` is superseded: it put LEVEL at x 144, where it read as one
  phrase with HIGH SCORE.

**Validation (MAME 0.276):**
- Screenshots: VIDEO ONLY MODE on the Video only life-start screen, USE ESCAPES TO PLAY PIN
  in Pro; LEVEL 1 on the first maze; a real level 2 after the automatic player cleared maze 1;
  9, 10, 99, 100 and 255 (test-only RAM write before the maze draw) all right-aligned.
- Eyes display validator against dx-build-10: PASSED, attract identical, AI suite 0
  mismatches, interrupt max 9,628 cycles. Unit tests OK.
- Not tested: two players (no level shown by design); reaching level 255 in play; Tighe's
  MAME and cabinet tests.

## The difficulty menu for two-player games (`dx-build-13_2026-12-20_1439`)

**Request (Tighe, 2026-12-20, no prompt ID):** two-player games always started in Easy (the menu
did not run, and DIFF kept its last value: 0 after power-on). He chose a selectable mode, one
setting for the whole session: "Let's go selectable".

**Evidence (runtime observations, MAME, original ROMs and dx-build-12):** two coins and 2 Players
Start make the MPU send one `$F2`; the dispatch entry `$8692` sends it to `$880E`, which calls
`$87F6` and marks a two-player game (`$602B` bit 1). The follow-up commands come as for `$F1`.
In a two-player game `$602B` bit 0 is the playing player at a death (`$9075`) and at the maze
draw (`$93C8`), but at the life start (`$8836`) it is still the previous player's: it changes at
`$8848`.

**Change** (`difficulty_menu4.asm`, `video_only4.asm`; spec `dx_08.json`, `make dx-2p-rom`):
- `$8692` points at the menu too. The menu remembers which start called it (MSTART `$62E8`)
  and goes on to `$87F6` or `$880E`.
- Video only keeps the carried-over energizers per player (VSAV0 `$62E6`, VSAV1 `$62E7`): a
  new game fills both; a lost life saves into the dying player's; a new maze fills the playing
  player's; the maze draw puts the playing player's into `$6042`.

**Validation (MAME 0.276):**
- **Two players, no input:** the menu showed; Pro; the MPU's queued commands followed in the
  original order; the players alternated as in the original.
- **Two players, Down:** Video only; escapes closed for both players; VIDEO ONLY MODE shown;
  player 1 died with `$99` and got `$99` back; player 2 started with `$FF`, ate them all and
  kept 0 while player 1 kept `$99`. No LEVEL in two-player games (2UP is there).
- **One player:** menu paths as before (no input Pro, Up Easy, Down Video only, Down + Right at
  once, a held stick ignored); Video only carries the energizers over a death as before.
- Eyes display validator against dx-build-12: PASSED, attract identical, AI suite 0
  mismatches, interrupt max 9,628 cycles. Unit tests OK.
- Not tested: Tighe's MAME and cabinet tests, including whether the real MPU waits through the
  menu on a two-player start as it does on a one-player start.

## LEVEL leftovers cleaned up (`dx-build-14_2026-12-20_1450`)

**Found while capturing the updated collage (2026-12-20), runtime observation:** "EL" and the
level number stayed on the PLAYER 1 screen after a death, and on the attract screens after
game over. Those screens do not clear the top lines, and `$9180` (called at each life start,
`$886F`, and at game over and power-on, `$87B3`) writes 1UP and 2UP in black; 2UP at `$0400`
covers LEV.

**Change** (`video_only5.asm` replaces `video_only4.asm`; spec `dx_09.json`, `make dx-rc-rom`):
LEVEL is redrawn from the `$889D` hook, which runs after `$9180` on the life-start screen. A new
`$87B3` hook runs `$9180` and then, if LEVEL was shown this game (LSHOWN `$62EA`), blanks
LEVEL and the number. LEVEL stays on the pinball and initials screens of a one-player game.

**Validation (MAME 0.276):**
- One player, Video only, three deaths and game over: the PLAYER 1 screen after each death
  shows LEVEL and the number; the attract screens after game over show no remnant.
- Two players: 2UP and player 2's score as before; no LEVEL.
- Unit tests OK.
- **Eyes display validator against dx-build-13: FAILED on one check,
  `attract_sprite_table_same_but_title_baby_timing`.** All other checks passed (AI suite 0
  mismatches, 0 wrong sprite tables, interrupt max 9,272 cycles). Cause, traced: power-on
  passes the game-over path (`$879C-$87B3`) at frame 572, so the new hook adds a few cycles
  there. The MPU handshake byte `$6000` then differs for one frame (582), the interrupt phase
  shifts slightly (`$6002` at a frame boundary, frame 1,197), and the per-interrupt random byte
  `$6031` follows. Attract screen changes and MPU commands happen on the same frames as
  dx-build-13 through frame 16,000, and the 8 screenshot points are identical; the title
  Baby's flight phase and a few screen-change frames differ.
- The build was committed in the repository as "Release Candidate 1.1 (Build #14)" (`3da546f`,
  2026-12-20 14:58), before this validation finished. Tighe's test results are not recorded here.

**Release (2026-12-20):** Tighe accepted `dx-build-14_2026-12-20_1450` as the release, including
the attract timing difference above. This record does not state which of his tests (MAME or
cabinet) the acceptance followed.

**Cabinet test (2026-12-20), physical observation:** Tighe ran `dx-build-14_2026-12-20_1450` on
his Baby Pac-Man cabinet: "it runs great!" The details of what he played were not stated.

## Namco font (`dx-font-build-01_2026-12-22_2329`)

**Request (Tighe, 2026-12-22):** after comparing mockups, "make a build using the namco font
vertically centered".

**Evidence:**
- Disassembly conclusion: the text routine `$8CEF` draws every character from the font
  table at `$F252-$F4C1` in U12. It holds 39 glyphs of 16 bytes (0-9, A-Z, blank, `&`, `.`); each is
  one 8×16 portrait cell. `$8D65` (`LDX #$F252`) is the table's only reference in dx-build-14,
  whose table is unchanged from the original.
- Measured: Baby's glyphs are 7×10 at cell rows 3-12. Pac-Man's (puckman tiles `$30-$39`,
  `$41-$5A`) are 7×7.
- Pac-Man, Galaga and Dig Dug (Tighe's sets) have no `&`. Galaga's period (tile `$2A`) is a
  2×2 dot; Pac-Man has no period, only pellets.

**Build:** `tools/graphics/apply_namco_font.py` applies the Namco glyphs to dx-build-14's U12 at
columns 0-6, rows 4-10. It reads them at build time from the user's Pac-Man tile ROM (puckman,
pacman or mspacman set, checked by the SHA-256 of the 36 glyphs). The period is the 2×2 dot,
and the `&` was drawn here in the same 2-pixel style. U12's compensation byte `$E000` makes the
chip sum to `$FF`. Only U12 changes (460 bytes). There is **no patch** in `patches/`, because a
patch would contain Namco's glyphs. U12 SHA-256 `b3a43e9f…99f4`, CRC32 `68f58fb9`, 16-bit sum
`D6FF`.

**MAME runtime observation:** the new font shows on every attract screen, the difficulty menu,
the PLAYER 1 screen and the in-game score and LEVEL line. The copyright lines are separate art
and are unchanged. Not yet run on the cabinet.

**Cabinet test (2026-12-23), physical observation:** Tighe ran `dx-font-build-01_2026-12-22_2329`
(U12) with `sound-build-27_2026-12-22_2057` (U29) on his cabinet: "everything works great!"

## NORMAL menu and stealth version (`dx-build-15_2026-12-29_1827`, `dx-build-17_2026-12-29_1828`)

**Request (Tighe, 2026-12-29):** a "stealth" version: hold P1 and P2 Start in attract to open
the mode menu (Easy, "Normal" (Was called Pro), Video Only), "the same screen we saw on start-up
but also says 'Press Player 1 Start to Save'"; no menu when a game starts. "We still want to keep
the menu version as well."

**Hardware limits, and Tighe's choices (2026-12-29):**
- Start and Coin do not reach the Vidiot (runtime observation, above), so the menu opens with a
  joystick code in attract, **Up, Up, Down, Down, Left, Right, Left, Right**, and saves with
  Right: **PUSH RIGHT TO SAVE**. Seeing Start would need an MPU ROM change.
- The Vidiot has no battery-backed RAM, and its power-on RAM test clears the saved mode. The
  stealth version is therefore **NORMAL after power-on**, and a saved mode lasts until the power
  is switched off.
- PRO is renamed NORMAL in **both** versions.

**dx-build-15 (menu version):** dx-build-14 with `specs/graphics/difficulty_menu5.asm`: only the
text PRO becomes NORMAL (spec `dx_10.json`, `make dx-normal-rom`).

**dx-build-17 (stealth version):** `specs/graphics/stealth_menu.asm` replaces the menu (spec
`dx_11.json`, `make dx-stealth-rom`):
- `$8690`/`$8692` (commands `$F1`/`$F2`): DIFF is set from the saved mode, VFRESH is set, and
  the game's own start runs, with no menu.
- `$A0F1` (`STB $3F,U`, the interrupt's stick store): outside games, the code is followed there.
  The attract loop can miss up to 17 frames while a screen draws (runtime observation,
  dx-build-14, `$829E` read tap), so a quick tap would be lost if the main loop checked the stick.
  A wrong press starts again; Up after Up, Up keeps the place; 2 seconds without a press start again.
- `$829E` (`LDA $2B,U`, the attract path, reached only when no MPU command is waiting): the menu
  opens there. It is the start-up menu's screen plus PUSH RIGHT TO SAVE (x 24-167, cell y 200,
  color 6). The marker starts at the saved mode. Up and Down move it; Right saves and shows the
  choice for 30 frames; 10 seconds without a move close it without saving. The picture is then
  cleared, and attract starts again from its first screen.
- RAM `$62EB-$62EF` (in the area found unused): code position, last stick, idle frames, open
  flag, saved mode (DIFF + 1; 0 = never saved = NORMAL).
- `dx-build-16_2026-12-29_1828` is superseded: after the menu closed, PUSH RIGHT TO SAVE stayed
  under the attract screens (runtime observation), because they do not repaint that line.

**Validation (MAME 0.276, runtime observations):**

| Check | Result |
|---|---|
| Menu version | the start-up menu reads EASY / NORMAL / VIDEO ONLY; Up then the timeout started an Easy game |
| Code in attract (8-frame presses) | the menu opened with the marker at NORMAL; Up then Right saved EASY; attract restarted cleanly from its first screen; the next one-player game started at once in Easy (DIFF 0), level 1 |
| Fast taps (2 frames on, 2 off) with an extra Up | opened |
| Wrong order (Right before Left) | did not open |
| Two moves, then no Right | closed after 10 s without saving (saved mode still 0) |
| Two coins during the menu, VIDEO ONLY saved | saved; the coins were handled after the menu (credit page shown) |
| Two-player start after saving VIDEO ONLY | DIFF 2: four energizers, closed escapes |
| Code during a game | ignored |
| Eyes display validator, both builds | the same single failure as the release dx-build-14 (title Baby attract timing, accepted 2026-12-20); every other check passed. Video interrupt median 956 cycles in the stealth build (933 in dx-build-14), longest 9,084 (9,272) |
| Unit tests | 145 OK; the new tests check that only the declared hooks and code changed |

Free ROM space after the stealth version: 504 bytes (690 after the menu version).

Not tested: Tighe's MAME and cabinet tests. Neither build has the Namco font
(`dx-font-build-01` was made from dx-build-14).

## Pacscalator fix (`dx-build-18_2026-12-29_1911`, `dx-build-19_2026-12-29_1911`)

**Report (Tighe, 2026-12-29, MAME):** on the Pacscalator screen a ghost rides down instead of
Baby, and an eyes sprite moves along the top. Seen in the DX 1.0 set (dx-build-14) and in the
new test sets; `directional-eyes-build-01` is correct.

**Cause (disassembly conclusion, then runtime observation):** the escape sequence `$90F3` parks
the sprites (`$85F6`) and calls the Pacscalator at `$911A` (`JSR $96A4`). The Pacscalator
moves Baby in sprite 0: the Y through WRITE (`$A016` -> `$BC66`), the X, pattern and color
straight to the VDP port. During a game the eyes display step (from the directional-eyes
builds) keeps sprites 0-13 in its shadow, takes direct writes only for sprites 4-8, and rebuilds
the table every frame. So sprite 0 kept ghost 0's pattern and color, with its eyes. Reproduced in
MAME by setting `$602C` bit 4 (test-only, from the test script) after 300 frames of maze play
under the automatic player: dx-build-14 shows a frightened ghost riding down.

**Fix:** `specs/graphics/pacscalator_fix.asm` hooks `$911A`. Before the Pacscalator it sets
SPAUSE (`$62F0`) and waits until the display step has handed the table back (FLAG `$6260`
cleared, the same path as after a game). It runs the Pacscalator as the original game does,
parks the sprites again (`$85F6`, which the sequence calls next anyway), and clears SPAUSE. The
next interrupt captures the table, as at a game's first interrupt. `eyes_rotate2.asm` is
`eyes_rotate.asm` with that one SPAUSE test in the display step; the release's
`eyes_rotate.asm` is unchanged.

- `dx-build-18` = dx-build-15 (menu version, NORMAL) + fix (spec `dx_12.json`, `make dx-normal-fix-rom`).
- `dx-build-19` = dx-build-17 (stealth version) + fix (spec `dx_13.json`, `make dx-stealth-fix-rom`).
- Font builds: `dx-font-build-04` (from 18), `dx-font-build-05` (from 19). MAME test sets with
  sound-build-27 and sound-build-26: `test-sets-02_2026-12-29_1918/`.

**Validation (MAME 0.276, runtime observations):**

| Check | Result |
|---|---|
| Forced Pacscalator, dx-build-14 | a ghost rides down (the bug) |
| Forced Pacscalator, dx-builds 18 and 19 | Baby rides down; SPAUSE set for the Pacscalator (about 110 frames), then the display step resumes; the pinball screen follows as before |
| Eyes display validator, both | the same single failure as the release (title Baby attract timing, accepted); video interrupt median and maximum equal to dx-builds 15 and 17 |
| Unit tests | 146 OK; the new test checks that only `$911A`, moved hook pointers and code changed |

Not tested: a Pacscalator reached by real play, the return from the pinball to the maze after
it, and Tighe's MAME and cabinet tests. The bug is also in DX 1.0 (dx-build-14).

## Font sheet (PNG source for the text font)

**Prompt 0365 (Tighe, 2026-12-30):** a clarification that the ordinary 8×8 uppercase alphabet and
numerals in Pac-Man (the "Atari font", first known in Kee Games' Quiz Show, 1976) are a typeface,
which US law excludes from copyright (verified fact: 37 CFR § 202.1(e), "Typeface as typeface").
The Namco font section above treated the glyphs as proprietary Namco artwork ("a patch would
contain Namco's glyphs"); under US law that was wrong. Other jurisdictions may differ.

**Request (Tighe, 2026-12-30):** "give me a file of the font exported from Pac-Man so I can edit
it ... We will use my PNG file as the source going forward so we don't need the ROMs for the
fonts. The only thing we would need the pac-man and ms-pac-man roms is for the sound ROM."

**Tool:** `tools/graphics/font_sheet.py`
- `export BUILD_DIR_OR_U12 SHEET.png [--preview ZOOM.png]` writes U12's whole font table
  (`$F252-$F4C1`, 39 cells) as a 118×69 PNG: each cell upright, 8 wide × 16 tall, one pixel per
  screen pixel, 13 per row (0-9; A-M; N-Z; blank & .) inside a 1-pixel grey (128,128,128) border.
  Ink is pure white, paper pure black; any other colour inside a cell is refused.
- `check SHEET.png` reads a sheet and reports problems.
- `apply_namco_font.py --sheet SHEET.png [--base BUILD_DIR]` builds from the sheet, all 39 cells,
  and reads no Pac-Man ROM.

**Checks:** the sheet exported from `dx-font-build-01` (the cabinet's U12), built back with
`--sheet` on dx-build-14 into a scratch folder, gave the same U12 SHA-256 (`b3a43e9f…99f4`) and
the same MAME archive SHA-256. Unit tests: 151 OK (new `tests/test_font_sheet.py` uses random
data only).

**Pending:** Tighe's edited sheet (the `&` and other characters). When it comes back it is
committed under `specs/graphics/` as the font source, and the font builds and test sets are made
from it. The exported sheet stays in ignored `artifacts/font-sheets/` until then.

**Tighe's sheet (2026-12-30):** `specs/graphics/dx_font.png` (SHA-256 `551cce2e…5c74`), Tighe's
edit of the export, saved as `…-tighe.png`. Only the `&` changed (a narrower, 1-pixel-stroke
upper loop). It is now `apply_namco_font.py`'s default source; `--from-rom` keeps the old method.

| Build | Base | U12 SHA-256 |
|---|---|---|
| `dx-font-build-06_2026-12-30_1007` | dx-build-14 (DX 1.0) | `7854fb5e6e12…` |
| `dx-font-build-07_2026-12-30_1007` | dx-build-18 (menu, NORMAL, Pacscalator fix) | same |
| `dx-font-build-08_2026-12-30_1007` | dx-build-19 (stealth, Pacscalator fix) | same |

Compared with the cabinet's dx-font-build-01 U12, only `$F4A4`, `$F4A5`, `$F4AC` (inside the `&`
cell `$F4A2-$F4B1`) and the compensation byte `$E000` differ; the chip sums to `$FF`. MAME test sets
with sound-builds 27 and 26: ignored `test-sets-03_2026-12-30_1007/`. Not tested: the new `&` on
screen in MAME, and on the cabinet.

## DX 1.1 release candidate (for Tighe's review)

**Request (Tighe, 2026-12-30):** "I want it added [the font patches]. I want this all packaged for
a 1.1 release for my review."

**Contents:** two versions in one zip, `Releases/BabyPacManDX-v1.1.zip` (SHA-256 `ee7d0b276ced…`).
- `patches/menu/`: `dx-font-build-07_2026-12-30_1007` (dx-build-18: menu with EASY, NORMAL, VIDEO
  ONLY; Pacscalator fix; Tighe's font).
- `patches/stealth/`: `dx-font-build-08_2026-12-30_1007` (dx-build-19: stealth menu by joystick
  code; Pacscalator fix; Tighe's font).
- Patches written by `tools/patches/make_patches.py` into `patches/dx-font-build-07…/` and `…08…/`;
  each was applied to the original set and reproduced its build exactly.
- `tools/release/make_release_zip.py` now makes 1.1 (1.0 was made at tag `v1.0`). It checks every
  patch and result against the manifests and the README's CRC32s. Two runs gave the same zip.
- `Releases/README.md` (end-user instructions) rewritten for 1.1; `patches/README.md` and
  `README.md` point at 1.1. `Releases/CHECKSUMS.txt` is now 1.1's (1.0's is in its zip).

**Checks:** the zip's patches applied to the original set reproduce both builds byte for byte.
MAME 0.276, both versions (runtime observation): boot, attract with the new font, the new `&` in
"ADVANCE FRUITS & TUNNEL". 156 tests OK.

**Not done:** Tighe's review; MAME play of the release sets; the cabinet. The README no longer says
the release was played on a real cabinet (1.0's did); add it back after the cabinet test. No tag.

## DX 1.2 stealth version: settings menu, FAST, extra characters (`dx-build-21_2026-12-30_1236`)

**Request (Tighe, 2026-12-30):** in the stealth version, a settings menu: "Baby Pac-Man DX 1.2
Settings ... Fruits Normal / Energizer, Video Only Mode On / Off, Speed Normal / Fast, Exit Menu ...
It also allows fruit behavior to be changes on the video only mode. The Speed should match the
speed mod that pac-man and ms pac-man have." Then, from mock-ups 01 and 02
(`artifacts/mockups/`): gray for the unselected value; "add the following characters if space is
availiable < > / -. The < and > can wrap around the selected option"; "The menu should only exit
using the 'Exit Menu' option"; "I like the cyan" (setting names). Left/Right sets a value was
proposed and not objected to. The menu version is unchanged.

**Design** (spec `specs/graphics/dx_14.json`, `make dx-settings-rom`; base: the 1.1 stealth spec
`dx_13.json`):
- `settings_menu.asm` replaces `stealth_menu.asm`. The same joystick code opens it. Up/Down move
  the marker over FRUIT, VIDEO ONLY MODE, SPEED and EXIT MENU; on a setting, Left sets the left
  value and Right the right one, at once; on EXIT MENU, Left or Right leaves. No timeout. The
  chosen value is yellow inside `< >`, the other gray; names cyan; heading and instructions red.
  Settings `SFRUIT $62F1`, `SVO $62F2`, `SSPEED $62F3` (0 = NORMAL / OFF / NORMAL after power-on;
  RAM `$62F1-$62FA` used, in the area found unused). A game starts with DIFF 2 if VIDEO ONLY MODE
  is ON, else DIFF 1.
- `fruit_fright2.asm`: the fruit frightens when `SFRUIT` is 1, in either mode (was: DIFF 0).
- `speed_fast.asm` + `eyes_returning2.asm` (FAST): see `docs/design/SPEED_MODE_RESEARCH.md`.
  Disassembly conclusion, confirmed in MAME on the original ROMs: Baby's step is gated at `$A6A4`
  (steps unless the frame count `$6002` ends in 0, or always while `$6008`'s low bits are set by an
  energizer), moves 1 pixel, and every path of it ends at `$AA81`, where the ghosts' part begins.
  FAST, during a game: the gate always steps (`SGATE`), and the first arrival at `$AA81` (DX's
  `JSR EFRAME`, now `JSR SFRAME`) runs the step once more from `$A696`. Baby: 2 pixels per frame;
  the ghosts' part still runs once per frame.
- `font_extra.asm` + generated `font_extra_glyphs.asm`: character codes `$5E-$61` are `< > / -`
  (the clamp at `$8D57` is `$61`; codes above `$61` are still the period), read by `FXSEL` from
  `FXTAB` in the free area because Baby's sprite shapes follow the font table. The 4 glyphs are
  cells 39-42 of `specs/graphics/dx_font.png` (drafts, for Tighe to redraw); `font_sheet.py
  extra-asm` writes the source and a unit test checks that it matches the sheet. U12 is unchanged
  from 1.1.
- `dx-build-20_2026-12-30_1235` is superseded: its menu moved register U, which the video interrupt
  uses as its `$6000` pointer (`STB $3F,U` at `$A0F1`), so the frame count stopped and the menu
  hung (runtime observation). dx-build-21 keeps U at `$6000`.

Free ROM after it: 42 bytes.

**Checks (MAME 0.276, runtime observations; RAM pokes are test-only):**

| Check | Result |
|---|---|
| Menu (code in attract) | as mock-up 02, with the new `< > / -`; Right on FRUIT, VIDEO ONLY MODE and SPEED set ENERGIZER, ON, FAST and redrew `< >`; the menu stayed open for a minute; Right on EXIT MENU left; the next one-player game started at once with DIFF 2 in the maze |
| FAST (`SSPEED` set during the game, auto-player, 6,000 frames) | Baby made 2 steps on 1,338 maze frames (1 on 45; 0 when stopped); 1.38 px/frame against 0.78 in NORMAL; red ghost 0.51 against 0.58 px/frame (different games); dots eaten cleanly along Baby's path (screenshots) |
| FRUIT (`SFRUIT` set during the game, fruit check, 30,000 frames) | ENERGIZER: the fruit eaten frightened the ghosts (right time, blue); NORMAL: it did not. One fruit eaten in each run |
| Font | the 39 cells in U12 are 1.1's (U12 SHA-256 `7854fb5e…`); "CREDIT 8" and the attract text as in 1.1 |
| Eyes display validator | the same single failure as releases 1.0 and 1.1 (title Baby attract timing, accepted); video interrupt median 958, longest 10,395 of 14,915 cycles (dx-build-19: 956, 9,084) |
| Interrupt length, auto-player 20,000 frames (`bpdx0032_timing.lua`) | NORMAL: median 999, longest 9,015 cycles; FAST: median 999, longest 11,421 of 14,915; no missed interrupt in maze play (the frame count `$6002` rose by 1 every frame: 8,163 and 8,421 frames) |
| Unit tests | 158 OK |

Not tested: Tighe's MAME and cabinet tests; FAST beyond level 1 (the auto-player stayed on level 1); the menu left open for longer than a minute. MAME test sets: `test-sets-04_2026-12-30_1241/` (dx-font-build-10 with sound-builds 27 and 26). Test runs now use a scratch `-nvram_directory`; before that, this session's runs used Tighe's `~/.mame/nvram/babypac` (credits and high scores).

## DX 1.2 release

**Request (Tighe, 2026-12-30):** "I want to add the releases of 1.1 and 1.2. Please add notes for
the code to enter the menu and that we have swtiched to the updated font for the builds."

- `Releases/BabyPacManDX-v1.2.zip` (SHA-256 `665cb76e86c4…`): `patches/menu/` = `dx-font-build-07` (the same
  as DX 1.1's Menu version), `patches/stealth/` = `dx-font-build-10_2026-12-30_1237` (patches
  written by `make_patches.py`, verified to reproduce the build). README.txt, CHECKSUMS.txt and the
  new RELEASE_NOTES.txt. Two runs gave the same zip.
- `Releases/RELEASE_NOTES.md` (new): 1.2, 1.1 and 1.0, with the joystick code to open the Stealth
  menu (1.1 mode menu, 1.2 settings menu) and the switch to the updated font in 1.1 and 1.2.
- `Releases/README.md` is now 1.2's (the code, the settings, the font note, the CRC32s);
  `patches/README.md` and `README.md` point at 1.2. `BabyPacManDX-v1.1.zip` is unchanged (its
  own README and CHECKSUMS inside); `Releases/CHECKSUMS.txt` is now 1.2's.
- `tools/release/make_release_zip.py` makes 1.2; 1.0 and 1.1 were made at tags `v1.0` and `v1.1`.
- Tag `v1.2`. Not cabinet-tested.
