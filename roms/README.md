# Local ROM handling

ROM files are intentionally absent and ignored by Git.

Place legally obtained, unmodified files in `roms/original/babypac/` or
`roms/original/babypac2/`, using MAME filenames. Alternatively place a MAME set ZIP
in a directory outside this repository and pass that directory as `BPDX_ROMPATH`.

Run:

```sh
python3 tools/roms/identify.py roms/original
BPDX_ROMPATH=roms/original ./tools/mame/verify-roms.sh
```

Never rename, edit, or overwrite the preserved originals. Build scripts must copy
input bytes into a new numbered output directory before applying changes.
