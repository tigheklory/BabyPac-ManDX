# Baby Pac-Man DX 1.0

Baby Pac-Man DX is a free upgrade for Bally's Baby Pac-Man. It replaces the 4 game chips on the
video board (the "Vidiot") and keeps everything else in the machine original. It has been played
on a real Baby Pac-Man cabinet.

**Sound upgrade:** a separate, optional new sound ROM (U29) with Pac-Man's (or Ms. Pac-Man's)
sounds, for DX or the original game: see [SOUND_README.md](SOUND_README.md).

New in DX:
- the ghosts look where they are going;
- a new title screen and a ghost names screen;
- after Start, choose EASY, PRO or VIDEO ONLY;
- VIDEO ONLY mode: the escape doors stay closed, all four energizers are lit on every maze, and
  the fruit changes each level;
- the level number is shown at the top right;
- the stray energizer marks on the maze are fixed.

## Download

**[BabyPacManDX-v1.0.zip](BabyPacManDX-v1.0.zip)**: on the next page, click the download button
(the arrow at the top right).

Inside the zip:
- `README.txt`: these instructions;
- `CHECKSUMS.txt`: checksums for your original files, the patches and the finished files;
- `patches/`: four small patch files, one per chip.

**No game ROMs are included.** The patches turn **your own** original Baby Pac-Man ROMs into the
DX ROMs.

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

Do this four times, once for each row of the table above.

1. Open **https://www.marcrobledo.com/RomPatcher.js/**
2. **ROM file:** choose the original file, for example `891-16-u09.764`.
3. Check that the **CRC32** shown matches the "Original" value in the table below. If it
   doesn't, you have the wrong file or the wrong version, and the patch won't work.
4. **Patch file:** choose the patch with the **same name** plus `.bps`, from the zip's `patches`
   folder. For example, `891-16-u09.764.bps`.
5. Click **Apply patch**. Your browser saves the new file.
6. **Rename the saved file to exactly the original name**, for example `891-16-u09.764`.
   Remove anything the patcher added, such as ` (patched)`. Keep the new files in a **separate
   folder** from your originals.

Leave Rom Patcher JS's other options as they are.

## Step 3: check the results (recommended)

Load each finished file into Rom Patcher JS as the ROM file. Its CRC32 should match the
"Finished" column below. If all four match, your files are exactly DX 1.0.

| Chip | File | Original CRC32 | Finished CRC32 |
|---|---|---|---|
| U9 | `891-16-u09.764` | `781e90e9` | `c918f9f0` |
| U10 | `891-11-u10.764` | `28f4df8b` | `b6d81578` |
| U11 | `891-05-u11.764` | `0a5967a4` | `c91e1ba6` |
| U12 | `891-06-u12.764` | `58cfe542` | `ae743f67` |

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
   - **GQ-4x4** (used for the cabinet-tested chips): GQUSBprg, from mcumall.com.
   - **TL866 / T48:** Xgpro, from xgecu.com, on Windows; minipro on Mac or Linux.
   - Any other programmer: the software that came with it.
3. **Label each chip** with its socket: U9, U10, U11, U12.
4. **Power off.** Note which way each chip faces, then replace the four chips on the video board.
   **Keep your originals.**
5. **Replace all four together.** The game's self-test checks every chip, so mixing DX chips with
   original chips won't work.

## Problems

- **The CRC32 of your original doesn't match:** your ROM is a different version, or the wrong
  file. You need Baby Pac-Man set 1.
- **The finished CRC32 doesn't match:** check that you used the patch with the same name as the
  file. Then patch the original again, not an already-patched file.
- **MAME runs the old game:** your original `babypac.zip` is being found first. Use `-rompath`
  pointing at the DX folder, as in the MAME steps above.

You can also make the files with the Python tool in this project; see
[patches/README.md](../patches/README.md).
