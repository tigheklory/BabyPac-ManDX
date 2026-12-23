# Baby Pac-Man DX Sound 1.1

A free sound upgrade for Bally's Baby Pac-Man. It replaces **one chip, the sound ROM U29** on the
video board, and works with the **original game or with DX**. It has been played on a real Baby
Pac-Man cabinet.

There are two versions; choose one:

| Version | Sounds |
|---|---|
| **Pac-Man** | The start tune at Pac-Man's pitch and speed, with Pac-Man's bass. Pac-Man's siren, which keeps playing while you eat dots, and Pac-Man's scared-ghost, dot, fruit, ghost-eaten, returning-eyes, death and credit sounds. |
| **Hybrid** | The same, but the scared-ghost, ghost-eaten and returning-eyes sounds are Ms. Pac-Man's. |

After a ghost is eaten, the returning-eyes sound plays for 2 seconds, then the scared-ghost sound
starts again. (Baby Pac-Man doesn't tell the sound board when the eyes are home, so the time is
fixed.)

New in 1.1: Pac-Man's returning-eyes sound in the Pac-Man version.

Baby Pac-Man's other sounds are its own.

## Download

**[BabyPacManDX-Sound-v1.1.zip](BabyPacManDX-Sound-v1.1.zip)**: on the next page, click the
download button (the arrow at the top right).

Inside the zip:
- `make_sound_rom.py`: the program that makes the new U29;
- `README.txt`: these instructions;
- `CHECKSUMS.txt`: checksums for the files it reads and for the finished U29.

**No game ROMs are included, and no patch file can be.** The new U29 is built from Pac-Man's own
sound data, so the program reads it from **your own** ROMs each time.

## What you need

1. **Your Baby Pac-Man ROMs:** MAME's `babypac.zip` (set 1, the first version), original or DX.
   Only the original U29 file in it is read; it must be the original `891-12-u29.764`.
2. **Your Pac-Man ROMs**, for Pac-Man's sound data: MAME's `puckman.zip`, or a `pacman` set that
   includes its PROMs, or `mspacman.zip` (it holds the Pac-Man files too).
3. **For the hybrid:** your **Ms. Pac-Man ROMs**, MAME's `mspacman.zip`.
4. **Python 3.8 or newer** (free):
   - **Windows:** from https://www.python.org/downloads/. In the installer, tick **"Add
     python.exe to PATH"**.
   - **Mac:** from https://www.python.org/downloads/.
   - **Linux:** usually already installed (`python3`).
5. For a cabinet: **1 blank 2764 or 27C64 EPROM** (8 KB) and an EPROM programmer.

## Make the new U29

1. Unzip `BabyPacManDX-Sound-v1.1.zip`, and put your `babypac.zip`, `puckman.zip` (and, for
   the hybrid, `mspacman.zip`) in the same folder as `make_sound_rom.py`. Leave them zipped.
2. Open a command window in that folder:
   - **Windows:** open the folder, click the address bar, type `cmd`, press Enter.
   - **Mac:** right-click the folder, then **New Terminal at Folder**.
   - **Linux:** open a terminal and `cd` to the folder.
3. Type one of these, then press Enter. On Windows, type `python` instead of `python3`.
   - **Pac-Man version:**

     ```
     python3 make_sound_rom.py babypac.zip puckman.zip
     ```

   - **Hybrid:**

     ```
     python3 make_sound_rom.py --hybrid mspacman.zip babypac.zip puckman.zip
     ```

4. It writes a new folder, `BabyPacManDX-Sound` (or `BabyPacManDX-Sound-Hybrid`), with:
   - `891-12-u29.764`: the new U29;
   - `babypac.zip`: your seven Baby Pac-Man files with the new U29, for MAME.

Your files are only read, never changed. If anything is wrong (a missing file, a different
version), it says so and writes nothing. If the folder already exists, it stops: delete or
rename the old folder first.

Using DX? Give it your **DX** `babypac.zip`. The MAME set it writes is then DX with the new sound.
The U29 file is the same either way.

## Check the result (recommended)

Your new `891-12-u29.764` should have these checksums. The MD5, SHA-1 and SHA-256 are in
`CHECKSUMS.txt`.

Both versions show the same GQ-4x4 checksum, so use the CRC32 to tell them apart.

| Version | CRC32 | GQ-4x4 checksum |
|---|---|---|
| Pac-Man | `e6ec191a` | `D5FF` |
| Hybrid | `4b44c92d` | `D5FF` |

## Play it in MAME

Run `mame babypac -rompath BabyPacManDX-Sound` (or `BabyPacManDX-Sound-Hybrid`). MAME will say
the checksums are wrong. That's normal for a modified game, so carry on past the message.

## Put it in your cabinet

1. Program `891-12-u29.764` into a blank **2764 or 27C64** EPROM, and **verify** it. In your
   programmer's software, choose the part number printed on your chip, and load the file as
   **binary**.
2. Programmer software:
   - **GQ-4x4** (used for the cabinet-tested chip): GQUSBprg, from mcumall.com. Its buffer
     checksum should match the table above before you write.
   - **TL866 / T48:** Xgpro, from xgecu.com, on Windows; minipro on Mac or Linux.
3. **Power off.** U29 is the sound ROM on the video board, next to the empty socket U30. Note
   which way the chip faces, then replace it. **Keep your original.**

## Problems

- **"has no original Baby Pac-Man set 1 sound ROM":** your `babypac.zip` has a different U29.
  It needs the original `891-12-u29.764`, even when the rest of the set is DX.
- **"has no Pac-Man sound PROM":** MAME's `pacman.zip` alone holds only the program ROMs. Use
  `puckman.zip`, a full `pacman` set, or `mspacman.zip`.
- **No sound at all in the cabinet:** read the chip back and compare its checksum with the table
  above. Try another blank, and check that the chip is the right way round with no bent pins.

Python versions: the program uses nothing newer than Python 3.8, but it has been run only on
Python 3.13.
