# Automated Vidiot decompilation

Prompt: `BABY-PAC-MAN-DX-TIGHE-USE-ONLY-INCREMENTAL-NO-REUSED-UNIQUE-PROMT-ID-0007`

Date: 2026-12-13 (America/New_York)

## Result

`make decompile-vidiot` now verifies the original set-1 archive, creates the 32 KiB
Vidiot image only in temporary storage, imports it as MC6809 at `$8000`, seeds the
original memory map and all eight vectors, runs Ghidra analysis to a stable function
count, exports one documentation-only C file per function, and writes inventories,
cross-references, failures, coverage and timing reports.

The pipeline uses only local Ghidra, Java, F9DASM, Python and ROM inputs. It requires
no AI, API key or network access after those tools are installed.

Production code remains native MC6809 assembly. Successful C generation is not
evidence that Ghidra recovered the original programmer's intent or correct types.

## Command

From the repository root:

```bash
make decompile-vidiot
```

Optional local overrides:

```bash
GHIDRA_INSTALL_DIR=/path/to/ghidra \
JAVA_HOME=/path/to/jdk \
BPDX_GHIDRA_WORKERS=12 \
BPDX_VIDIOT_DECOMP_OUT=/path/to/output \
make decompile-vidiot
```

The installed validation environment was Ghidra 12.0.4, Temurin JDK 21.0.10,
F9DASM 1.83, and 24 workers.

## Tool selection

The requested `totekuh/ghidra-decomp` was evaluated first. Its current interface is
well suited to generic bulk exports: it retains an analyzed project, supports resumed
per-function output, parallel workers, a raw image base, one entry address, C files,
indexes and xrefs. It was not selected here because the documented CLI does not expose
pre-analysis scripts for seeding all MC6809 vectors, the mirrored Vidiot hardware map,
or repository-owned annotations. Its own documented write-back workflow is separate.

`clearbluejar/ghidrecomp` offers threaded decompilation and persistent projects through
PyGhidra, but would add a Python package layer without solving the Vidiot-specific
seeding more simply.

Native `analyzeHeadless` was therefore the smallest installed solution. Ghidra's own
`ParallelDecompiler` supplies parallel per-function decompilation, so no custom worker
pool or third-party runtime dependency was needed.

Evaluated upstream projects:

- <https://github.com/totekuh/ghidra-decomp>
- <https://github.com/clearbluejar/ghidrecomp>

## Pipeline architecture

`tools/analysis/decompile-vidiot.sh` performs the orchestration:

1. Runs the established `prepare_protocol_disassembly.py`, which verifies the archive
   and every member before constructing `video_8000.bin` under a unique `/tmp`
   directory.
2. Runs F9DASM independently at offset `$8000` and retains its complete output only in
   the ignored local artifact directory.
3. Imports the raw image with language `6809:BE:16:default`, compiler spec `default`,
   and base address `$8000`.
4. Runs `SeedVidiot.java` before analysis to create the hardware address windows,
   mark I/O volatile, define the vector words, seed vector entry points, and apply the
   verified labels/comments in `analysis/ghidra/vidiot_set1_symbols.tsv`.
5. Runs Ghidra auto-analysis with `-max-cpu` set to the requested worker count.
6. Runs `ExportVidiot.java`, which uses Ghidra's parallel decompiler and writes C,
   function inventory, call/data xrefs, failures, required spot checks and coverage.
7. Reprocesses the persistent project until two consecutive passes report the same
   function count. It stops with an error if the count does not stabilize within four
   passes.

## Original memory map modeled

| Address window | Model | Permissions |
|---|---|---|
| `$0000-$1FFF` | MPU/Vidiot bidirectional latch window | read/write, volatile |
| `$2000-$2FFF` | U7 PIA registers mirrored from `$2000-$2003` | read/write, volatile |
| `$4000-$4FFF` | TMS9928A ports mirrored from `$4000-$4001` | read/write, volatile |
| `$6000-$63FF` | 1 KiB physical Vidiot RAM | read/write |
| `$6400-$7FFF` | Seven byte-mapped aliases of `$6000-$63FF` | read/write |
| `$8000-$FFFF` | Four original 8 KiB Vidiot ROMs in socket order | read/execute |

The vector table is defined as eight 16-bit pointers:

| Vector word | Target | Role |
|---:|---:|---|
| `$FFF0` | `$8010` | reserved vector stub |
| `$FFF2` | `$8013` | SWI3 stub |
| `$FFF4` | `$8016` | SWI2 stub |
| `$FFF6` | `$8019` | FIRQ stub |
| `$FFF8` | `$801C` | IRQ stub |
| `$FFFA` | `$801F` | SWI stub |
| `$FFFC` | `$E17C` | NMI handler |
| `$FFFE` | `$E016` | reset handler |

## Incremental preservation

The ignored project is retained at:

```text
.ghidra/projects/baby_pacman_dx_vidiot_set1_mapped.gpr
.ghidra/projects/baby_pacman_dx_vidiot_set1_mapped.rep/
```

Later executions use `-process video_8000.bin` rather than importing or overwriting
the program. Seed application is idempotent:

- an existing user-defined primary symbol is not renamed;
- a verified seed label is created only when missing;
- a seed comment fills only an empty plate comment;
- existing functions, types, signatures, comments and other research stay in the
  persistent project.

Generated C and reports are regenerated from the current project. They are derived
documentation, not the annotation database.

## Local outputs

All outputs are ignored by Git under `artifacts/ghidra/vidiot-set1/`:

| Path | Contents |
|---|---|
| `functions/*.c` | One documentation-only pseudocode file per discovered ROM function |
| `functions.csv` | Function entries, names, body/instruction sizes, caller/callee counts and status |
| `xrefs.tsv` | Instruction references with source function, target function and target symbol |
| `failures.tsv` | Failed or timed-out decompilations; header-only when none fail |
| `spot_checks.tsv` | Ghidra instruction and containing C export for the seven required addresses |
| `stats.json` | Final stable counts and latest analysis/export timing |
| `stats-pass*.json` | Per-pass results for the current command |
| `passes.tsv` | Convergence and timing history for the current command |
| `pipeline_seconds.txt` | End-to-end command time including preparation and F9DASM |
| `input_sha256.txt` | Original archive and prepared Vidiot image hashes |
| `reference/vidiot_f9dasm.asm` | Complete local F9DASM reference; never committed |
| `reference/f9dasm_spot_checks.txt` | F9DASM lines for the required addresses |
| `logs/` | Ghidra, script, console and F9DASM logs |

The Ghidra database, complete F9DASM output, C output and ROM-derived binaries are not
tracked by Git.

## Actual validation results

The input hashes were:

```text
archive_sha256=e9048fce81fb549e6bf9e8d8cedc72619b1f4f48cb5ea93f4b511aa5505cfb09
vidiot_image_sha256=78be881c35477f75d534e59b108a2954d580565b41b277818dc250e0b30c1f9e
```

A clean project required three passes to reach a stable function inventory:

| Pass | Mode | Functions | Decompilation | Analysis | Export |
|---:|---|---:|---|---:|---:|
| 1 | cold import | 88 | 88 success, 0 failure | 12.153762 s | 4.809151 s |
| 2 | incremental process | 110 | 110 success, 0 failure | 5.621491 s | 4.934889 s |
| 3 | incremental confirmation | 110 | 110 success, 0 failure | 4.087837 s | 4.969431 s |

The clean end-to-end command took 50.284 seconds. The subsequent stable
incremental command completed in one pass with 110 successful decompilations, zero
failures, 5.491249 seconds of analysis, 4.816150 seconds of export, and 15.014 seconds
end to end. Times are wall-clock observations on this host, not performance promises.

Final stable ROM classification:

| Classification | Bytes | Percent |
|---|---:|---:|
| Ghidra-defined instructions | 13,699 | 41.81% |
| Ghidra-defined data | 801 | 2.44% |
| Unclassified | 18,268 | 55.75% |
| Total | 32,768 | 100.00% |

“Unclassified” means Ghidra has not defined the byte as an instruction or data item.
It does not prove that the byte is unused or non-code.

## Required spot checks

| Address | Ghidra instruction | F9DASM instruction | C export containing it | Result |
|---:|---|---|---|---|
| `$8091` | `LDA #0x38` | `LDA #$38` | `8091_PIA_INIT_8091.c` | PIA setup writes are retained; volatile I/O prevents dead-store removal |
| `$8123` | `JSR 0x8A3A` | `JSR Z8A3A` | `8091_PIA_INIT_8091.c` | `$F0` wait/dequeue loop appears in the containing initialization function |
| `$8502` | `PSHS A` | `PSHA` | `8502_SOUND_SELECT_8502.c` | Both U7 B data writes and `$3C/$34` control writes appear |
| `$8A3A` | `PSHS X,B` | `PSHS X,B` | `8A3A_DEQUEUE_MPU_8A3A.c` | Ring wait, index increment/mask, read and consumer update appear |
| `$8A52` | `PSHS X` | `PSHX` | `8A52_ENQUEUE_MPU_8A52.c` | Ring-full wait, write and producer update appear |
| `$A01F` | `PSHS B,A` | `PSHD` | `A01F_STATUS_IRQ_A01F.c` | CA flag tests and U7 status set/clear operations appear |
| `$A120` | `LDB 0x30,U` | `LDB $30,U` | `A03D_FUN_a03d.c` | Physical latch transmit, status ACK, fast command classes and incoming ring path appear |

The mnemonic aliases differ in places (`PSHA` versus `PSHS A`, for example), but the
bytes and operations agree. `$8123` and `$A120` are labels inside larger Ghidra
functions rather than separate function entries.

## Limitations

- The MC6809 stack-return idiom at `$8A50/$8A68` is rendered as an unrecovered indirect
  call/jump by the decompiler. The surrounding ring behavior agrees with the original
  instructions, but the generated C return model is not literal source recovery.
- Parameters, return types, `U`-relative structures and many function boundaries still
  need human verification. Generic names remain where no verified name exists.
- Function and byte counts describe this Ghidra analysis state, not ground truth.
- The pipeline does not cover the MC6800 MPU or MC6803 sound ROM, does not implement
  heuristic Code Finder, and does not create an HTML dashboard.
- No gameplay behavior was changed or semantically inferred from C generation.

## Recommended next task

Use the persistent project to define a verified Vidiot RAM structure rooted at
`U=$6000` and correct the signatures/calling conventions of the protocol routines at
`$8091`, `$8502`, `$8A3A`, `$8A52`, `$A01F`, and the containing `$A03D` function.
Re-run this pipeline to measure how those annotations improve the documentation-only C
without beginning gameplay modification or assembly reconstruction.
