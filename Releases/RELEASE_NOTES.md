# Baby Pac-Man DX release notes

Each release replaces the 4 game chips on the video board (U9, U10, U11, U12). How to make and
install the files: [README.md](README.md).

## DX 1.3

Download: [BabyPacManDX-v1.3.zip](BabyPacManDX-v1.3.zip). Two versions: **Menu** and **Stealth**.

**Stealth version: a new setting, FLICKER, in the settings menu** (now "BABY PAC-MAN DX 1.3
SETTINGS"; opened as before with **Up, Up, Down, Down, Left, Right, Left, Right** in attract mode).
- **LESS** (the setting at power-on): when the ghosts crowd together, some ghosts' eyes are drawn
  into the maze picture instead of on top of it, as TI-99/4A Pac-Man does, so they flicker much
  less. Those eyes take the color of the maze around them, so maze 1 (levels 1, 4, 7, 10, 13 and
  16) has white dots and a white ghost house door, for white eyes. Near a wall edge an eye can
  show the wall's color.
- **MORE:** the ghost eyes as in DX 1.2: they take turns when the ghosts crowd together, and maze
  1's dots stay yellow.
- The maze color data is tidied so that eyes drawn into the maze are mostly white. Nothing else on
  the screen changes.
- The settings last until the machine is switched off; at power-on they are NORMAL, OFF, NORMAL,
  LESS.

**Menu version:** the same as DX 1.1 and 1.2.

Upgrading from 1.2 or 1.1: Stealth, program all four chips again; Menu, nothing changes.

## DX 1.2

Download: [BabyPacManDX-v1.2.zip](BabyPacManDX-v1.2.zip). Two versions: **Menu** and **Stealth**.

**Stealth version: new settings menu.**
- **To open it:** in attract mode (no game being played), push the joystick
  **Up, Up, Down, Down, Left, Right, Left, Right**. Let the stick go back to the middle after each
  push. If you stop for 2 seconds, start the code again.
- The menu, "BABY PAC-MAN DX 1.2 SETTINGS", has three settings:
  - **FRUIT:** NORMAL, or ENERGIZER (eating the fruit frightens the ghosts);
  - **VIDEO ONLY MODE:** OFF, or ON (the escape doors stay closed);
  - **SPEED:** NORMAL, or FAST (Baby moves twice as fast, like the Pac-Man speed-up; the ghosts keep
    their normal speed).
- Up and down move Baby between the settings; left and right choose a value, which is shown in
  yellow between `< >` and takes effect at once. To leave, move Baby to **EXIT MENU** and push
  left or right.
- The settings last until the machine is switched off; at power-on they are NORMAL, OFF, NORMAL.
- FRUIT and VIDEO ONLY MODE are now separate, so the fruit can frighten the ghosts in VIDEO ONLY
  mode too.

**Font:** both versions use the updated arcade-style font, in the style of Pac-Man's, with a
redrawn `&`. The Stealth version adds four characters, `< > / -`, for the settings menu.

**Menu version:** the same as DX 1.1.

Upgrading from 1.1: Stealth, program new U9, U10 and U11 (U12 is unchanged); Menu, nothing changes.

## DX 1.1

Download: [BabyPacManDX-v1.1.zip](BabyPacManDX-v1.1.zip). Two versions: **Menu** and **Stealth**.

- **Two versions.** Menu: after Start, choose EASY, NORMAL or VIDEO ONLY. Stealth: no menu at
  Start; the owner chooses a mode for every game.
- **To open the Stealth mode menu:** in attract mode, push the joystick **Up, Up, Down, Down, Left,
  Right, Left, Right**. Push up or down to choose a mode, then push right to save it. The menu
  closes without saving after 10 seconds without a move. The saved mode lasts until the machine
  is switched off; at power-on it is NORMAL.
- PRO is now called **NORMAL**.
- **Font:** the game's text switched to the updated arcade-style font, in the style of Pac-Man's,
  with a redrawn `&`.
- **Pacscalator fix:** Baby, not a ghost, is shown riding the Pacscalator from the maze back to the
  playfield.

Upgrading from 1.0: all four chips change.

## DX 1.0

Download: [BabyPacManDX-v1.0.zip](BabyPacManDX-v1.0.zip). One version.

- The ghosts look where they are going.
- A new title screen and a ghost names screen.
- After Start, choose EASY, PRO or VIDEO ONLY.
- VIDEO ONLY mode: the escape doors stay closed, all four energizers are lit on every maze, and the
  fruit changes each level.
- The level number is shown at the top right.
- The stray energizer marks on the maze are fixed.
- Baby Pac-Man's original font.
