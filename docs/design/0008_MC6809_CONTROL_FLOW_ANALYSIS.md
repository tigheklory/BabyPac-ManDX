# MC6809 control-flow analysis

Prompt: `BABY-PAC-MAN-DX-TIGHE-USE-ONLY-INCREMENTAL-NO-REUSED-UNIQUE-PROMT-ID-0008`

Date: 2026-12-13 (America/New_York)

## Result

The Prompt 0007 function coverage was not broadly missing function boundaries. The
large `$A03D` function is an original contiguous interrupt handler, while the inflated
computed-flow counts and false returns came from limitations in Ghidra 12.0.4's
installed MC6809 SLEIGH semantics.

The pipeline now applies ROM-specific, byte-verified flow overrides and fixed-target
reference classifications before exporting C. It does not edit generated C, modify
the installed processor module, disassemble unknown bytes, or split functions based
on size.

## Root causes

### `$A03D` is a real large interrupt handler

The original instruction path is:

```text
$801C IRQ stub -> $A013 thunk -> $A03D handler ... $BC5A RTI
```

`$BC5B - $A03D` is 7,198 bytes. F9DASM and the original bytes show no `RTS` between
the `$A03D` entry and the single terminating `RTI` at `$BC5A`. The region contains
many branches and 288 extended `JSR` instructions to helpers, but those calls do not
make their caller separate functions. The corrected analysis therefore leaves
`FUN_a03d` at 7,198 instruction bytes.

This is original program organization, not an incorrectly merged function. Splitting
it to make the generated C smaller would invent boundaries unsupported by the ROM.

### Stack returns are modeled as computed jumps

Installed file `Ghidra/Processors/MC6800/data/languages/6x09_pull.sinc` implements the
`PULS ... PC` form by pulling a word and executing SLEIGH `goto [t]`. That is a valid
architectural description of loading PC, but Ghidra consequently treats the idiomatic
subroutine return as an indirect jump instead of a return.

The original Vidiot code has 19 defined and verified `PULS ... PC` return sites. Each
site was checked against its original bytes, surrounding save/restore behavior and
callers. The manifest at `analysis/ghidra/vidiot_control_flow.tsv` supplies exact
expected bytes; analysis fails rather than applying an override if any byte differs.

### Fixed extended calls and jumps are emitted as computed flow

Installed `6x09.sinc` uses a common `OP2J` constructor and emits `call [target]` for
`JSR` and `goto [target]` for `JMP`. As a result, even the fixed extended forms
`BD hh ll` and `7E hh ll` receive computed-flow references.

The workaround changes only references whose original opcode proves a fixed 16-bit
destination:

- opcode `$BD`, extended `JSR`, becomes `UNCONDITIONAL_CALL`;
- opcode `$7E`, extended `JMP`, becomes `UNCONDITIONAL_JUMP`.

Indexed forms remain computed. Examples intentionally left computed include
`JSR [A,X]` at `$82EC`, `JSR [,X]` at `$9550`, the indexed command jump at `$86B8`,
and the reset-vector-indirect `JMP [$FFFE]` at `$8786`.

## Implementation

`CorrectVidiotControlFlow.java` runs after Ghidra analysis and before export. It:

1. validates the language and every manifest byte sequence;
2. applies `FlowOverride.RETURN` to the 19 verified stack returns;
3. applies a branch override to the verified indirect reset jump;
4. reclassifies fixed extended `JSR` and `JMP` flow references;
5. writes a machine-readable correction inventory and summary;
6. writes a correction-version marker so the first upgrade of a persistent project
   receives an additional convergence pass.

The rules are idempotent. Ghidra's analyzers regenerate nine extended-call reference
types in the `$E000` ROM area on every pass; the post-analysis script deliberately
reapplies those nine classifications before every export.

Generated local reports are:

| Path | Purpose |
|---|---|
| `artifacts/ghidra/vidiot-set1/control_flow_corrections.tsv` | Per-site instruction, before/after flow and evidence |
| `artifacts/ghidra/vidiot-set1/control_flow_correction_stats.json` | Applied rule and reference counts |
| `artifacts/ghidra/vidiot-set1/control_flow_version.txt` | Persistent-pipeline correction version |

## Separate-project safety test

The correction was first tested in a separate local project under
`/tmp/bpdx-0008-flow-test.O6QV9S/`. The existing persistent project was not used until
the separate project stabilized at the same code/data coverage with zero failures.

The separate cold run stabilized in three passes:

| Pass | Functions | Analysis | Export |
|---:|---:|---:|---:|
| 1 | 88 | 11.212059 s | 4.570034 s |
| 2 | 111 | 4.341127 s | 4.922066 s |
| 3 | 111 | 4.240436 s | 4.979893 s |

End-to-end cold time was 50.270 seconds. A subsequent one-pass incremental run took
13.454 seconds in that isolated project.

## Before and after

| Metric | Prompt 0007 | Corrected | Change |
|---|---:|---:|---:|
| Discovered functions | 110 | 111 | +1 verified interrupt-return entry |
| Successful C exports | 110 | 111 | +1 |
| Failed decompilations | 0 | 0 | unchanged |
| Instruction bytes | 13,699 | 13,699 | unchanged |
| Data bytes | 801 | 801 | unchanged |
| Unclassified bytes | 18,268 | 18,268 | unchanged |
| `$A03D` instruction bytes | 7,198 | 7,198 | unchanged |
| `UNCONDITIONAL_CALL` references | 50 | 532 | +482 corrected extended calls |
| `COMPUTED_CALL` references | 484 | 1 | -482 fixed calls and -1 reset jump |
| `COMPUTED_CALL_TERMINATOR` references | 2 | 2 | unchanged |
| `UNCONDITIONAL_JUMP` references | 135 | 336 | +201 corrected extended jumps |
| `COMPUTED_JUMP` references | 229 | 29 | -201 fixed jumps and +1 reset jump |
| Generated-C warning comments | 96 | 26 | -70 |
| Unrecovered-jumptable warnings | 32 | 0 | -32 |
| Incremental end-to-end time | 15.014 s | 13.638 s | -1.376 s observed |

Reference counts are rows in `xrefs.tsv`, not unique instructions. In particular, one
indexed switch instruction can have many computed-jump target references. Runtime is
a wall-clock observation on this host, not a performance guarantee.

## Verified representative corrections

| Address | Original instruction | Before | After |
|---:|---|---|---|
| `$8123` | `BD 8A 3A` / `JSR $8A3A` | computed call | unconditional call |
| `$A184` | `BD 80 25` / `JSR $8025` | computed call | unconditional call |
| `$A1E3` | `7E BB 5F` / `JMP $BB5F` | computed jump | unconditional jump |
| `$8A50` | `35 94` / `PULS PC,X,B` | indirect jump/call warning | return producing the dequeued byte |
| `$8A68` | `35 90` / `PULS PC,X` | indirect jump/call warning | normal return |
| `$82EC` | `AD 96` / `JSR [A,X]` | computed call | computed call, intentionally unchanged |
| `$86B8` | `6E 95` / `JMP [B,X]` | computed jump | computed jump, intentionally unchanged |
| `$8786` | `6E 9F FF FE` / `JMP [$FFFE]` | computed call | computed jump |

The `$8A3A` export now returns the dequeued byte and `$8A52` ends with a normal
return. Neither contains an `UNRECOVERED_JUMPTABLE` call.

## The new `$9036` function

The additional function is evidence-supported rather than a count-driven split.
Both vector stubs at `$8016` and `$801F` contain fixed extended jumps to `$9036`.
The byte at `$9036` is `$3B`, `RTI`, making it a one-instruction interrupt-return
handler.

F9DASM's linear pass starts at `$9035` and displays bytes `00 3B` as a direct `NEG`
instruction, so it does not show the alternate entry. Following the original vector
targets demonstrates that execution intentionally begins at the second byte. Correct
direct-jump references allow Ghidra's next analysis pass to discover that entry.

## Main-project validation

After the separate test, `make decompile-vidiot` upgraded the existing ignored Ghidra
project without recreating it. The final stable one-pass incremental run reported:

```text
functions=111
decompiled_successfully=111
decompilation_failures=0
executable_bytes=13699
data_bytes=801
unclassified_bytes=18268
analysis_seconds=4.267935
export_seconds=4.728943
pipeline_seconds=13.638
```

The original archive remained unchanged at SHA-256
`e9048fce81fb549e6bf9e8d8cedc72619b1f4f48cb5ea93f4b511aa5505cfb09`.

## Remaining limitations

- The workaround is intentionally set-1-ROM-specific for stack returns. A general
  processor-module fix would need to distinguish idiomatic returns from legitimate
  stack-computed transfers and be tested across other MC6809 programs.
- Indexed calls and jump tables remain computed even when Ghidra infers target sets;
  this is correct unless a fixed destination is independently proven.
- The 26 remaining warning comments concern other decompiler/type limitations and
  were not changed without evidence.
- Function discovery and generated C still do not establish semantic understanding,
  unused-byte status, or physical cabinet compatibility.

## Recommended next task

Use the corrected control-flow foundation to define the verified Vidiot RAM structure
rooted at `U=$6000` and refine function signatures. Keep that semantic/type work
separate from control-flow discovery and retain native MC6809 assembly for production.
