# Baby Pac-Man DX 1.3

Baby Pac-Man DX is a free upgrade for Bally's Baby Pac-Man. It replaces the 4 game chips on the
video board (the "Vidiot") and keeps everything else in the machine original.

**Sound upgrade:** a separate, optional new sound ROM (U29) with Pac-Man's (or Ms. Pac-Man's)
sounds, for DX or the original game: see [SOUND_README.md](SOUND_README.md).

There are two versions of DX 1.3; choose one:

| Version | How the game is set up |
|---|---|
| **Menu** | After Start, a menu asks at every game: EASY, NORMAL or VIDEO ONLY. Unchanged from DX 1.1 and 1.2. |
| **Stealth** | No menu at Start. The owner opens a **settings menu** with a joystick code in attract mode: FRUIT, VIDEO ONLY MODE, SPEED and FLICKER. |

**Code to open the Stealth settings menu:** in attract mode (no game being played), push the
joystick **Up, Up, Down, Down, Left, Right, Left, Right**.

**Font:** both versions use the updated arcade-style font, in the style of Pac-Man's, for all the
game's text (with a redrawn `&`).

New in 1.3 (Stealth version):
- a fourth setting, **FLICKER**, LESS or MORE:
  - **LESS** (the setting at power-on): when the ghosts crowd together, some ghosts' eyes are
    drawn into the maze picture instead of on top of it, so they flicker much less. Those eyes
    take the color of the maze around them, so on maze 1 (levels 1, 4, 7, 10, 13 and 16) the dots
    and the ghost house door are white, for white eyes;
  - **MORE:** the ghost eyes as in DX 1.2. They take turns when the ghosts crowd together, so they
    flicker more, and maze 1's dots stay yellow;
- the settings menu reads "BABY PAC-MAN DX 1.3 SETTINGS".

New in 1.2 (Stealth version):
- a **settings menu**, "BABY PAC-MAN DX 1.2 SETTINGS", with three settings, each changed on its
  own: **FRUIT** (NORMAL or ENERGIZER), **VIDEO ONLY MODE** (OFF or ON) and **SPEED** (NORMAL or
  FAST). The fruit can now frighten the ghosts in VIDEO ONLY mode too;
- **FAST speed**, like the Pac-Man and Ms. Pac-Man speed-up: Baby moves twice as fast; the ghosts
  keep their normal speed;
- the font has four new characters, `< > / -`, used on the settings menu.

New in 1.1 (both versions):
- **two versions**, Menu and Stealth;
- PRO is now called **NORMAL**;
- the arcade-style font;
- **Pacscalator fix:** when Baby rides the Pacscalator from the maze back to the playfield, Baby
  is shown riding it again. In DX 1.0 a ghost was shown instead.

All releases: see [RELEASE_NOTES.md](RELEASE_NOTES.md).

Still in DX:
- the ghosts look where they are going;
- a new title screen and a ghost names screen;
- EASY mode (Menu version) or FRUIT ENERGIZER (Stealth version): eating the fruit frightens the
  ghosts, as an energizer does;
- VIDEO ONLY mode: the escape doors stay closed, all four energizers are lit on every maze, and
  the fruit changes each level;
- the level number is shown at the top right;
- the stray energizer marks on the maze are fixed.

## Download

**[BabyPacManDX-v1.3.zip](BabyPacManDX-v1.3.zip)**: on the next page, click the download button
(the arrow at the top right).

Inside the zip:
- `README.txt`: these instructions;
- `CHECKSUMS.txt`: checksums for your original files, the patches and the finished files;
- `patches/menu/` and `patches/stealth/`: four small patch files in each, one per chip. Use the
  folder of the version you chose.

**No game ROMs are included.** The patches turn **your own** original Baby Pac-Man ROMs into the
DX ROMs.

## Choosing a mode

**Menu version.** After you press Start, the menu shows EASY, NORMAL and VIDEO ONLY, with Baby
on NORMAL. Push the joystick up or down to move Baby, then push right to start in that mode. If
you do nothing, the game starts after 10 seconds in the mode Baby is on.

- **EASY:** eating the fruit frightens the ghosts, as an energizer does.
- **NORMAL:** the fruit only scores points, as in the original game (called PRO in DX 1.0).
- **VIDEO ONLY:** for playing just the video part. The escape doors stay closed, so Baby never
  goes to the pinball.

**Stealth version.** Games start at once, with the saved settings.
1. In attract mode (no game being played), push the joystick **Up, Up, Down, Down, Left, Right,
   Left, Right**. Let it go back to the middle after each push. If you stop for 2 seconds, start
   the code again.
2. The settings menu opens. Push **up or down** to move Baby to a setting. Push **left or right**
   to choose its value; the chosen value is shown in yellow between `< >`. It takes effect at once.
3. To leave, move Baby to **EXIT MENU** and push left or right. The menu stays open until you do.

| Setting | Values |
|---|---|
| FRUIT | NORMAL: the fruit only scores points. ENERGIZER: eating the fruit frightens the ghosts. |
| VIDEO ONLY MODE | OFF: the normal game. ON: the escape doors stay closed, so Baby never goes to the pinball; all four energizers on every maze. |
| SPEED | NORMAL: Baby's normal speed. FAST: Baby moves twice as fast (2 pixels every frame), like the Pac-Man speed-up; the ghosts keep their normal speed. |
| FLICKER | LESS: crowded ghosts' eyes are drawn into the maze, so they flicker much less; white dots on maze 1. MORE: the eyes take turns, as in DX 1.2; yellow dots on maze 1. |

The settings last **until the machine is switched off**. At power-on they are always NORMAL,
OFF, NORMAL, LESS. (The video board has no memory that keeps a setting through power-off.)

## What you need

1. **Your original Baby Pac-Man ROM files** (the first version, called "set 1"; MAME's
   `babypac.zip`). The second version, `babypac2`, will not work.
2. **A web browser.** The patching is done on a free web page, Rom Patcher JS:
   **https://www.marcrobledo.com/RomPatcher.js/**
3. To put it in a cabinet: **4 blank 2764 or 27C64 EPROMs** (8 KB) and an EPROM programmer.

## Step 1: get your original files ready

- If your ROMs are in `babypac.zip`, **unzip it** into a folder. On Windows, right-click, then
  Extract All. On Mac, double-click it.
- You will patch these four files:

  | File | Chip on the video board |
  |---|---|
  | `891-16-u09.764` | U9 |
  | `891-11-u10.764` | U10 |
  | `891-05-u11.764` | U11 |
  | `891-06-u12.764` | U12 |

- The other three files (`891-u2.732`, `891-u6.732`, `891-12-u29.764`) are not changed.
  Keep them for MAME.

## Step 2: patch each of the four files

Do this four times, once for each row of the table above. Use the patches from **one** folder
only: `patches/menu/` or `patches/stealth/`.

1. Open **https://www.marcrobledo.com/RomPatcher.js/**
2. **ROM file:** choose the original file, for example `891-16-u09.764`.
3. Check that the **CRC32** shown matches the "Original" value in the table below. If it
   doesn't, you have the wrong file or the wrong version, and the patch won't work.
4. **Patch file:** choose the patch with the **same name** plus `.bps`, from your version's
   folder. For example, `patches/menu/891-16-u09.764.bps`.
5. Click **Apply patch**. Your browser saves the new file.
6. **Rename the saved file to exactly the original name**, for example `891-16-u09.764`.
   Remove anything the patcher added, such as ` (patched)`. Keep the new files in a **separate
   folder** from your originals.

Leave Rom Patcher JS's other options as they are.

## Step 3: check the results (recommended)

Load each finished file into Rom Patcher JS as the ROM file. Its CRC32 should match the
"Finished" column for your version below. If all four match, your files are exactly DX 1.3.

| Chip | File | Original CRC32 | Finished CRC32, Menu | Finished CRC32, Stealth |
|---|---|---|---|---|
| U9 | `891-16-u09.764` | `781e90e9` | `a9800762` | `500e17c9` |
| U10 | `891-11-u10.764` | `28f4df8b` | `8eb966e0` | `8a0dd96a` |
| U11 | `891-05-u11.764` | `0a5967a4` | `9c8f395e` | `d5513c18` |
| U12 | `891-06-u12.764` | `58cfe542` | `cca8d133` | `ae4d343a` |

The Menu version's files are the same as DX 1.1's and 1.2's.

The MD5, SHA-1 and SHA-256 checksums for every file are in `CHECKSUMS.txt`.

## Play it in MAME

1. Make a folder called `babypac`, and put in it the **4 finished files** and the **3 unchanged
   originals** (`891-u2.732`, `891-u6.732`, `891-12-u29.764`). Seven files in all.
2. Put that `babypac` folder inside a new folder, for example `C:\BabyPacDX`.
3. Run `mame babypac -rompath C:\BabyPacDX`.

Keep the DX folder separate from your original `babypac.zip`, so MAME doesn't mix them up.
MAME will say the checksums are wrong. That's normal for a modified game, so carry on past the
message.

## Put it in your cabinet

1. Program each finished file into a blank **2764 or 27C64** EPROM, and **verify** it. In your
   programmer's software, choose the part number printed on your chip.
2. Programmer software:
   - **GQ-4x4**: GQUSBprg, from mcumall.com.
   - **TL866 / T48:** Xgpro, from xgecu.com, on Windows; minipro on Mac or Linux.
   - Any other programmer: the software that came with it.
3. **Label each chip** with its socket: U9, U10, U11, U12.
4. **Power off.** Note which way each chip faces, then replace the four chips on the video board.
   **Keep your originals.**
5. **Replace all four together, from the same version.** The chips work only as a set: mixing DX
   chips with original chips, or Menu chips with Stealth chips, won't work.

**Upgrading:**
- from DX 1.0: all four chips change, so program all four again;
- from DX 1.1 or 1.2 Stealth to 1.3 Stealth: all four chips change;
- DX 1.1 and 1.2 Menu are the same as DX 1.3 Menu: nothing to change.

## Problems

- **The CRC32 of your original doesn't match:** your ROM is a different version, or the wrong
  file. You need Baby Pac-Man set 1.
- **The finished CRC32 doesn't match:** check that you used the patch with the same name as the
  file, from your version's folder. Then patch the original again, not an already-patched file.
- **MAME runs the old game:** your original `babypac.zip` is being found first. Use `-rompath`
  pointing at the DX folder, as in the MAME steps above.
- **The Stealth settings menu doesn't open:** it opens only in attract mode, not during a game. Push each
  direction firmly and let the joystick return to the middle between pushes.

You can also make the files with the Python tool in this project; see
[patches/README.md](../patches/README.md).
