# Baby Pac-Man DX patches

These patches turn **your own** original Baby Pac-Man ROMs into the experimental DX builds.
No ROMs are included. All builds are experimental. Only Tighe's own testing in MAME has been
done, on the builds marked as tested, and none has been tested on a cabinet.

## What you need

- The original **Baby Pac-Man set 1** ROMs, as the MAME `babypac.zip` or the seven files.
  The tool checks every file's SHA-256 against `original_set` in each `manifest.json` and stops
  if anything differs. Set 2 is not supported.
- **Python 3.8 or newer.** Nothing else: no Pillow, MAME or assembler.

Your original files are only read, never changed.

## Make a ROM set

List the builds:

```sh
python3 patches/apply_patch.py --list
```

Linux or WSL, from the repository folder:

```sh
python3 patches/apply_patch.py maze-artwork-build-02 ~/roms/babypac.zip ~/dx/maze-artwork-build-02
```

Windows, in Command Prompt or PowerShell, from the repository folder (use `py` if `python`
is not found):

```bat
python patches\apply_patch.py maze-artwork-build-02 C:\roms\babypac.zip C:\dx\maze-artwork-build-02
```

The output folder must not exist yet. It receives:

- `babypac.zip`, ready for MAME;
- `roms/`, one file per EPROM, including the unchanged ones.

The tool prints which sockets changed.

## MAME

Point MAME at the output folder. It is a modified set, so MAME reports wrong checksums; that is
expected.

```sh
mame babypac -rompath ~/dx/maze-artwork-build-02 -window -skip_gameinfo
```

Keep your original `babypac.zip` somewhere MAME does not search first, or use `-rompath` as
shown so the patched set is used.

## Programming EPROMs

Only Vidiot board ROMs change. The MPU ROMs U2 and U6 and the sound ROM U29 never change.
Each manifest's `patched` list names the sockets to replace:

| Socket | File | Changed by |
|---|---|---|
| Vidiot U9 | `891-16-u09.764` | 0025 and every build from 0026 on |
| Vidiot U10 | `891-11-u10.764` | 0019, and every build from 0026 on |
| Vidiot U11 | `891-05-u11.764` | maze artwork builds |
| Vidiot U12 | `891-06-u12.764` | ghost art, frightened ghost and maze artwork builds |

1. Program each changed file from `roms/` into a blank 8 KiB EPROM of the same type as the chip
   it replaces (MAME files of this size are 2764-type). Check the part on your board before
   buying.
2. Verify the programmed chip against the file.
3. Power off. Note each chip's orientation, then swap only the listed sockets. Keep the originals.

Replace all listed chips of a build together: every chip carries a checksum byte, and the game's
self-test checks each one. Mixing chips from different builds is not supported.

## Checking the files yourself

Each `manifest.json` lists, for each changed file, the original SHA-256, the patch and the
expected patched SHA-256. Patches are standard **BPS**, so other BPS tools such as Floating IPS
(Flips) can apply them one file at a time. If you do that, compare the result with
`patched_sha256` yourself.

## For developers

`tools/patches/make_patches.py` writes these folders from the local builds and requires each
patch to reproduce its build exactly from the original archive. New numbered builds add their
patches automatically. See `BUILD_HISTORY.md`.
