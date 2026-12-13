# Build and development instructions

## Host

The verified host is Debian 13 under WSL2 with WSLg. Native Linux MAME is already
available and is the preferred starting point: its executable and Linux-side project
paths are reproducible, and WSLg is active. No Windows MAME executable was found in
the searched locations, so there is no measured Windows-MAME advantage yet.

Run `make env` for the live status. It intentionally returns nonzero while required
tools are absent.

## Tool installation

Already verified in ignored `.tools`: LWTOOLS 4.25 and GitHub CLI 2.107.0. They are
not committed binaries. To install the remaining Debian packages, Tighe can run:

```sh
sudo apt-get update
sudo apt-get install gh lua5.4 openjdk-25-jdk crasm zip
```

Ghidra 12.2 is the current official release inspected for this assignment and requires
a 64-bit Java 25 JDK. Download the official release, verify its published SHA-256
`2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67`, and extract
outside this repository. Its source defines built-in language ID
`6809:BE:16:default`, which is appropriate for the Vidiot CPU. The same language
definition lists external aliases for 6800/6801/6803, but it still loads the 6809
Sleigh specification; that is not proof of MC6803 opcode support. Validate a known
6803 fixture or select a dedicated processor module/tool before analyzing U29. Do not
commit Ghidra databases.

## ROM identification

```sh
python3 tools/roms/identify.py roms/original
./tools/mame/verify-roms.sh
```

The owner-supplied set currently resides at `roms/babypac.zip`, so use
`python3 tools/roms/identify.py roms` and `BPDX_ROMPATH=roms` for that archive.

The identifier prints SHA-256 for local files and ZIP members without extracting them.
MAME publishes CRC32 and SHA-1 only; the set-2-only U9 SHA-256 remains unknown until
that owner-supplied file is hashed.

## Assembly

The scripts require an explicit source and output; there is deliberately no placeholder
game program to mistake for an implementation.

```sh
./tools/build/assemble-video.sh src/video/main.asm builds/0001/video.bin
./tools/build/assemble-sound.sh src/sound/main.asm builds/0001/sound.bin
```

The video script emits a raw binary and listing. The sound script selects `crasm`,
whose package supports 6800/6801/6803; opcode/output validation against U29 is still
required before it becomes authoritative.

## MAME

```sh
BPDX_ROMPATH=roms/original BPDX_SET=babypac make mame
BPDX_ROMPATH=roms/original BPDX_SET=babypac make mame-debug
BPDX_ROMPATH=roms/original BPDX_SET=babypac make smoke
```

Override `MAME_BIN` to compare a different Linux or Windows MAME build. Scripted tests
will live under `tests/mame`; no test may bypass the MPU/Vidiot interface and then be
presented as a protocol result.

## Automated Vidiot decompilation

Run the fully local MC6809 analysis and documentation export with:

```sh
make decompile-vidiot
```

The command verifies `roms/babypac.zip`, prepares the 32 KiB image temporarily,
imports it at `$8000` with `6809:BE:16:default`, seeds the original memory map and
vectors, and processes the persistent ignored Ghidra project until function discovery
stabilizes. It uses all detected CPUs by default; set `BPDX_GHIDRA_WORKERS` to cap it.

Set `GHIDRA_INSTALL_DIR` and `JAVA_HOME` only when automatic discovery under
`$HOME/tools` is not appropriate. Generated C, reports and logs are under
`artifacts/ghidra/vidiot-set1/`; the incremental database is under `.ghidra/projects/`.
Both are ignored and must not be committed. See
`docs/design/0007_AUTOMATED_VIDIOT_DECOMPILATION.md` for the output schema, measured
results and limitations.

The pipeline also applies the byte-verified set-1 control-flow rules in
`analysis/ghidra/vidiot_control_flow.tsv`. Correction details are written to
`control_flow_corrections.tsv` and `control_flow_correction_stats.json` in the same
ignored artifact directory. See `docs/design/0008_MC6809_CONTROL_FLOW_ANALYSIS.md`
for the processor-definition root cause and before/after measurements.

## Git while `.git` is managed read-only

Use `./tools/git-local.sh status` and other normal subcommands. When the empty mounted
`.git` is no longer present:

```sh
mv .git-local .git
git status
```

Do not run that migration while the managed `.git` mount exists.

## GitHub

Authenticate interactively, then create exactly one private repository after checking
that it does not already exist:

```sh
.tools/gh-2.107.0/bin/gh auth login
.tools/gh-2.107.0/bin/gh repo view baby-pacman-dx
.tools/gh-2.107.0/bin/gh repo create baby-pacman-dx --private
```

Add the verified URL as `origin` and push `main`. Never infer the owner name or report
a URL/push until the CLI confirms it.
