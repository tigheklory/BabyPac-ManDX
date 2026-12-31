# Baby Pac-Man DX: how to make the ROMs

> **Easiest way:** download the ready-made zip from the [Releases](../Releases/) folder. It has
> the four patches, step-by-step instructions using a web-page patcher (nothing to install), and
> all the checksums. The rest of this page is the Python method.

## Which patch to use

**For the current release, Baby Pac-Man DX 1.3, use one of these folders:**

> ## `dx-font-build-07_2026-12-30_1007`: Menu version
> ## `dx-color-build-06_2026-12-31_1231`: Stealth version

The two versions are described in [Releases/README.md](../Releases/README.md); every release in
[Releases/RELEASE_NOTES.md](../Releases/RELEASE_NOTES.md). DX 1.2 was `dx-font-build-07…` (Menu, the
same as 1.3's) and `dx-font-build-10_2026-12-30_1237` (Stealth). DX 1.1 was `dx-font-build-07…`
(Menu) and `dx-font-build-08_2026-12-30_1007` (Stealth); DX 1.0 was
`dx-build-14_2026-12-20_1450`. Ignore every other folder here. They are older test builds, kept only as a record.
In particular, **`directional-eyes-build-16` is not newer**. Despite its higher number, it's an
earlier stage that the DX builds were based on. Build numbers only count within their own name
(`dx-build-…`, `directional-eyes-build-…`, and so on).

DX 1.3 changes **4 chips** on the video
board (the "Vidiot"): **U9, U10, U11 and U12**. The other chips stay as they are: the pinball
board's U2 and U6, and the sound chip U29.

No ROM files are included here. You make them from **your own original ROMs**, and the tool checks
that your originals are the right ones before it writes anything.

## What you need

| What | Where to get it |
|---|---|
| **Your original Baby Pac-Man ROMs, set 1.** Either MAME's `babypac.zip` or the seven chip files. Set 2 (`babypac2`) will not work. | Read them from your own chips, or use your own MAME set. |
| **This project's files** | [Download v1.2 as a ZIP](https://github.com/tigheklory/BabyPac-ManDX/archive/refs/tags/v1.3.zip), then unzip it. |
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
py patches\apply_patch.py dx-font-build-07_2026-12-30_1007 C:\roms\babypac.zip C:\BabyPacDX-1.3
```

If `py` isn't found, type `python` instead.

**Mac or Linux:**

```sh
python3 patches/apply_patch.py dx-font-build-07_2026-12-30_1007 ~/roms/babypac.zip ~/BabyPacDX-1.3
```

That makes the Menu version. For the Stealth version, use `dx-color-build-06_2026-12-31_1231`
instead.

Instead of a zip file, you can give a folder that holds the seven original chip files.

### 3. Check the result

If it worked, it prints:

```
Built dx-font-build-07_2026-12-30_1007 in ...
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
mame babypac -rompath "C:\BabyPacDX-1.3"
```

On Mac or Linux, give your own folder, such as `~/BabyPacDX-1.3`.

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

- **GQ-4x4:**
  - Software: GQUSBprg, from [mcumall.com](https://www.mcumall.com/). It runs on Windows.
  - Device setting: choose the exact maker and part number printed on your chip.
  - Load the file, Write, then Verify.
- **Any other programmer:** use the software that came with it.
- **TL866 / T48 (XGecu) programmers:**
  - Windows: Xgpro, from [xgecu.com](http://www.xgecu.com/en/).
  - Mac and Linux: the free [minipro](https://gitlab.com/DavidGriffith/minipro).

## Checking the files yourself (optional)

After programming, check each file's SHA-256 against this table. These are the DX 1.3 results:

| Chip | Menu version SHA-256 | Stealth version SHA-256 |
|---|---|---|
| U9 `891-16-u09.764` | `6e88577a8677e4f9e0a93b669a69812716da061d5ad968ad95b3bca07408394d` | `9667feb0b76b138c3e917eac01ffd780cc88e2c8083760c5789e60cef7de8f06` |
| U10 `891-11-u10.764` | `5c84c4e6f1492977ace6346e02934376c16d9d43ba64c8df58ab7c3e3c64a461` | `d6ce2dcd90719fd9dd9c257b27facc5e822d4e6ffa6dd36aa12392df6d781d48` |
| U11 `891-05-u11.764` | `bd39e22ec5b9f61976666496bfb3db74c691e30a390444b220850dd9e877f896` | `ae7fcd7d6bb1b6772b0d885197ad10d81e6f1046e9d5f12292721b3fffe36dfe` |
| U12 `891-06-u12.764` | `7854fb5e6e12a8fd306f3b0423ac97631f360a0eff225ad7f7f506d4eb8782b0` | `4e9952c9a1044875c58343b952e671f8d558058d0742f6bd1b36b98d64d4695e` |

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
