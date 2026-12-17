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

## Semantic Vidiot ROM builds

The permanent semantic builder consumes only the verified owner-supplied set-1
archive and emits generated artifacts under the ignored `artifacts/semantic/`
directory. Build one profile or validate all three profiles with:

```sh
make semantic-stock
make semantic-classic-plus
make semantic-dx
make semantic-validate
```

`semantic-validate` runs the isolated fixture suite, builds `stock`, `classic_plus`
and `dx` twice, compares every generated artifact for determinism, verifies the
four U9-U12 members byte-for-byte, accounts for every byte, and confirms that the
input archive hash did not change. The current Classic+ and DX profiles contain no
modifications, so all three combined outputs have the original SHA-256
`78be881c35477f75d534e59b108a2954d580565b41b277818dc250e0b30c1f9e`.

Look up an original address in a generated map, or reverse a destination address:

```sh
python3 tools/semantic/rom_remapper.py lookup \
  --map artifacts/semantic/dx --direction forward --address 0xA01F
python3 tools/semantic/rom_remapper.py lookup \
  --map artifacts/semantic/dx --direction reverse --address 0xA01F
```

The v1 builder implements only fixed-size, in-place replacements with exact original-
byte preconditions. Length-changing relocation is represented by the map schema but
is rejected in production profiles until a complete original reference manifest exists.
The Prompt 0017 MC6809 relocation engine is available for evidence-complete fixtures.
LWASM-authored
replacement objects can be consumed as hash-pinned file sources; the empty profiles
do not invoke the assembler. See
`docs/design/0015_SEMANTIC_ROM_REMAPPER_FOUNDATION.md` for the schemas, artifacts and
guarantees.

Validate the native MC6809 variable-layout engine independently with:

```sh
make semantic-relocation-validate
```

This assembles an original and expected fixture with LWASM, applies a `+2/-2` reflow,
repairs declared branches, absolute/PCR references, pointer/dispatch tables and vectors,
then uses F9DASM as an independent instruction reference. Generated results are under
`artifacts/semantic/mc6809-relocation-fixture/`.

After `make decompile-vidiot`, audit whether original-ROM evidence is sufficient for a
production relocation:

```sh
make semantic-relocation-readiness
```

The current result is deliberately blocked: 17,990 original bytes remain unclassified,
so no complete original reference inventory or free-space claim is possible. Details are
in `docs/design/0017_MC6809_SEMANTIC_REMAPPER_PORT.md`.

Prompt 0019 adds one independently gated original-ROM experiment. Build and audit the
bounded SAT-accessor reorder with:

```sh
make semantic-relocation-0019
./tools/mame/validate_0019.sh
```

The experimental U9-U12 files, MAME archive, maps, provenance and repair logs are under
`artifacts/semantic/experiments/0019-sat-accessor-swap/`. Visually test it with:

```sh
BPDX_ROMPATH="$PWD/artifacts/semantic/experiments/0019-sat-accessor-swap/mame-roms" \
  BPDX_SET=babypac ./tools/mame/run.sh
```

This does not enable general production reflow. It proves only the evidence-complete
`$BC5B-$BC6E` permutation described in
`docs/design/0019_SAT_ACCESSOR_RELOCATION.md`.

Prompt 0025 adds a variable-length relocation of original code. Build and validate it with:

```sh
make semantic-relocation-0025
make mame-validate-0025
```

The builder refuses to replace an existing output that differs; pass `--output` to
`tools/semantic/build_variable_relocation.py` for a changed experiment. Both need
the Ghidra export from `make decompile-vidiot`. See
`docs/design/0025_VARIABLE_LENGTH_ORIGINAL_ROM_RELOCATION.md`.

Prompt 0026 builds and validates the individual-ghost-color experiment with:

```sh
make ghost-colors-0026
make mame-validate-0026
```

Validation needs Python Pillow, takes about two minutes and temporarily uses about 4 GB
of temporary space. See `docs/design/0026_INDIVIDUAL_GHOST_COLORS.md`.

Prompt 0028 exports the original ghost graphics to ignored local artifacts, and compares
them with MAME's screen:

```sh
make ghost-graphics-0028
make mame-validate-0028
```

The validation needs the 0026 outputs. Pac-Man frames need the
`puckman` set, or `pacman.5e` and `pacman.5f`, in a ZIP in `roms/`. See
`docs/design/0028_ORIGINAL_GHOST_GRAPHICS_EXTRACTION.md`.

Tighe's ghost body art is built into a test ROM set, then compared with the 0026 set, with:

```sh
make ghost-artwork
make mame-validate-ghost-artwork
```

The PNGs are local and not in Git. `specs/graphics/ghost_artwork_build_01.json` records their
hashes; edited art needs a new numbered build.

Edit the frightened ghost PNGs in `artifacts/graphics/frightened-ghost-artwork/`, then:

```sh
make frightened-ghost-artwork
make frightened-ghosts-rom
make mame-validate-0030
```

Each change of art creates a new numbered build and prints its MAME command. See
`docs/design/0030_DEDICATED_FRIGHTENED_GHOST_FRAMES.md`.

Prompt 0031 exports maze references and creates missing working artwork, then checks them in
MAME. It needs Pillow, MAME and the `babypac`, `puckman` and `mspacman` sets:

```sh
make maze-graphics-0031
make mame-validate-0031
```

Edit only `artifacts/graphics/0031-maze-artwork/working-artwork/`. See
`docs/design/0031_MAZE_GRAPHICS_EXTRACTION.md`.

Tighe's maze walls are built into a test ROM set and checked in MAME with:

```sh
make maze-artwork-rom
make mame-validate-maze-artwork
```

See `docs/design/MAZE_ARTWORK_BUILDS.md`.

Tighe's artwork is tracked in `artwork/`, and builders use it by default. After editing in the
working folders, copy the edits in with `make import-artwork`, or build straight from working
files with `make frightened-ghosts-rom ARTWORK=artifacts/graphics/frightened-ghost-artwork` or
`make maze-artwork-rom MAZE1=artifacts/graphics/0031-maze-artwork/working-artwork/maze-1_EDIT_layers_tighe.ora`.
Only the original `roms/babypac.zip` is needed; earlier builds are not.

Users without the toolchain apply the patches in `patches/`; see `patches/README.md`.
`make patches` regenerates them from local builds and checks each one.

New numbered builds are named with the local date and time, such as
`maze-artwork-build-03_2026-12-17_0930`, and are listed in `BUILD_HISTORY.md`. No build is
ever overwritten. Identical art reuses its existing build.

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

## Namco ghost AI (Prompt 0032)

Needs LWASM in `.tools/lwtools-4.25`, MAME and the original `babypac` set; the reference check
also needs `puckman`. The build starts from tracked sources, not from earlier build folders.

```sh
make namco-ai-rom              # numbered, date-stamped build, its patches and a history row
make mame-validate-namco-ai    # nine MAME games against the reference, schedule and timing
make namco-eyes-check          # the shared eyes routine alone against maze-artwork-build-02
make namco-reference           # the reference against the original Pac-Man program
```

See `docs/design/0032_NATIVE_NAMCO_GHOST_AI.md`.
