# Baby Pac-Man DX: how to make the ROMs

> **Easiest way:** download the ready-made zip from the [Releases](../Releases/) folder. It has
> the four patches, step-by-step instructions using a web-page patcher (nothing to install), and
> all the checksums. The rest of this page is the Python method.

## Which patch to use

**For the current release, Baby Pac-Man DX 1.0, use this folder:**

> ## `dx-build-14_2026-12-20_1450`

Ignore every other folder here. They are older test builds, kept only as a record.
In particular, **`directional-eyes-build-16` is not newer**. Despite its higher number, it's an
earlier stage that the DX builds were based on. Build numbers only count within their own name
(`dx-build-…`, `directional-eyes-build-…`, and so on).

DX 1.0 has been played on a real Baby Pac-Man cabinet. It changes **4 chips** on the video
board (the "Vidiot"): **U9, U10, U11 and U12**. The other chips stay as they are: the pinball
board's U2 and U6, and the sound chip U29.

No ROM files are included here. You make them from **your own original ROMs**, and the tool checks
that your originals are the right ones before it writes anything.

## What you need

| What | Where to get it |
|---|---|
| **Your original Baby Pac-Man ROMs, set 1.** Either MAME's `babypac.zip` or the seven chip files. Set 2 (`babypac2`) will not work. | Read them from your own chips, or use your own MAME set. |
| **This project's files** | [Download v1.0 as a ZIP](https://github.com/tigheklory/BabyPac-ManDX/archive/refs/tags/v1.0.zip), then unzip it. |
| **Python 3** (free; version 3.8 or newer) | Windows and Mac: [python.org/downloads](https://www.python.org/downloads/). Linux: usually already installed. |

Nothing else is needed to make the files.

### Installing Python

- **Windows:**
  1. Run the installer from python.org.
  2. On its first screen, tick **"Add python.exe to PATH"**, then click Install.
- **Mac:**
  1. Run the installer from python.org.
  2. You may need to restart Terminal afterwards.
- **Linux:**
  1. Type `python3 --version` in a terminal.
  2. If it isn't installed, use your package manager. On Ubuntu or Debian: `sudo apt install python3`.

## Make the ROMs: three steps

### 1. Open a terminal in the project folder

Open a terminal in the folder you unzipped. It contains `patches`, `README.md` and the
other project files.

- **Windows:** open the folder in File Explorer, click the address bar, type `cmd` and press Enter.
- **Mac:** open Terminal, type `cd `, with a space, drag the folder onto the window, and
  press Enter.
- **Linux:** open a terminal in the folder, or `cd` to it.

### 2. Run the patch tool

Replace the ROM path with where **your** `babypac.zip` is. The last name is a **new** folder that
the tool creates. It must not exist yet.

**Windows:**

```bat
py patches\apply_patch.py dx-build-14_2026-12-20_1450 C:\roms\babypac.zip C:\BabyPacDX-1.0
```

If `py` isn't found, type `python` instead.

**Mac or Linux:**

```sh
python3 patches/apply_patch.py dx-build-14_2026-12-20_1450 ~/roms/babypac.zip ~/BabyPacDX-1.0
```

Instead of a zip file, you can give a folder that holds the seven original chip files.

### 3. Check the result

If it worked, it prints:

```
Built dx-build-14_2026-12-20_1450 in ...
Replace these EPROMs on the Vidiot board:
  Vidiot U9 891-16-u09.764  ...
  Vidiot U10 891-11-u10.764  ...
  Vidiot U11 891-05-u11.764  ...
  Vidiot U12 891-06-u12.764  ...
```

If your originals are wrong or incomplete, it prints **"Stopped"**, names the file, and writes
nothing usable. Your original files are only read, never changed.

The new folder holds:

- **`babypac.zip`**, ready for MAME;
- **`roms/`**, one file per chip. The four files for U9-U12 are the ones to program.

## Play it in MAME

Use `-rompath` so MAME uses the new set, not your original one:

```sh
mame babypac -rompath "C:\BabyPacDX-1.0"
```

On Mac or Linux, give your own folder, such as `~/BabyPacDX-1.0`.

MAME will warn that the checksums are wrong. That's expected for a modified set. Continue past
the warning.

## Put it in your cabinet

1. **Get 4 blank 8 KB EPROMs**, type 2764 or 27C64, the same size as the original chips. Check the
   chips on your board first.
2. **Program and verify** each one. The chips must stay in these places:

   | File in `roms/` | Socket on the Vidiot board |
   |---|---|
   | `891-16-u09.764` | U9 |
   | `891-11-u10.764` | U10 |
   | `891-05-u11.764` | U11 |
   | `891-06-u12.764` | U12 |

3. **Power off.** Note which way each chip faces, swap the four chips, and **keep your
   originals**.
4. **Replace all four together.** The game's self-test checks every chip, so mixing DX chips
   with original or older-build chips won't work.

### EPROM programmer software

- **GQ-4x4 (used for the cabinet-tested chips):**
  - Software: GQUSBprg, from [mcumall.com](https://www.mcumall.com/). It runs on Windows.
  - Device setting: choose the exact maker and part number printed on your chip.
  - Load the file, Write, then Verify.
- **Any other programmer:** use the software that came with it.
- **TL866 / T48 (XGecu) programmers:**
  - Windows: Xgpro, from [xgecu.com](http://www.xgecu.com/en/).
  - Mac and Linux: the free [minipro](https://gitlab.com/DavidGriffith/minipro).

## Checking the files yourself (optional)

After programming, check each file's SHA-256 against this table. These are the DX 1.0 results:

| Chip | SHA-256 |
|---|---|
| U9 `891-16-u09.764` | `795876f43f7514db142c836b4bd76ab9b2596ea555ff9c76799a18074dd0a1da` |
| U10 `891-11-u10.764` | `ca3bbb395f824d9df0aa3c6def329b8f3e53ab772f43d08661b0666f2eade776` |
| U11 `891-05-u11.764` | `63e6635a9c81b3084960f26a872a64fd65d0ff93431c29435cf0e1beefcfa3a1` |
| U12 `891-06-u12.764` | `2a931a8002c1b977adb7b63d01f40b3f6ffe121cfdab547e3f15061bd8678c6e` |

To print a file's SHA-256:
- **Windows:** `certutil -hashfile file SHA256`
- **Mac:** `shasum -a 256 file`
- **Linux:** `sha256sum file`

### Other BPS patchers

The `.bps` files in the release folder are standard **BPS** patches, one per chip. If you'd rather
not use Python, other patchers can apply them, one file at a time:

| Patcher | Notes |
|---|---|
| [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/) | Runs in a web browser |
| [Floating IPS (Flips)](https://github.com/Alcaro/Flips/releases) | Desktop program |

Apply each patch to the original file with the same name, from the "Original" column below. Then
compare the result with the SHA-256 table above. The original set-1 files should have these
SHA-256 values:

| Chip | Original | SHA-256 |
|---|---|---|
| U9 | `891-16-u09.764` | `b80e79a5661d4cef39d6956d216b47646814a79d0e1aff111033681b91cc9810` |
| U10 | `891-11-u10.764` | `ec0986073df17adcb9a38a77a9d5e7a8294def9b0144adaa14942335a145e379` |
| U11 | `891-05-u11.764` | `dbf6327e882b3c764225c09fa4ab1f5a783ab7cda87da0eba0f2be8e3d0a9852` |
| U12 | `891-06-u12.764` | `3addad9cbcdc90534633bb4c18bd84795d370b4b5451166d448037f0663e04dc` |

These patchers have not been tested with these files. The Python tool has been.

---

## Older builds (for developers)

The other folders are earlier test builds. Each `manifest.json` describes one. The same tool
lists them all:

```sh
python3 patches/apply_patch.py --list
```

`tools/patches/make_patches.py` writes these folders from the local builds. It requires each
patch to reproduce its build exactly from the original set. See `BUILD_HISTORY.md`.
