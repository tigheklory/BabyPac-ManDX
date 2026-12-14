# Automated ROM code and data discovery

Prompts:

- `BABY-PAC-MAN-DX-TIGHE-USE-ONLY-INCREMENTAL-NO-REUSED-UNIQUE-PROMT-ID-0009`
- continuation `BABY-PAC-MAN-DX-TIGHE-USE-ONLY-INCREMENTAL-NO-REUSED-UNIQUE-PROMT-ID-0010`

Date: 2026-12-13 (America/New_York)

## Decision

Reject Heuristic Code Finder for the Vidiot pipeline. The tested upstream revision
compiled against the installed Ghidra, but its ROM-block assumptions, generated MAME
metadata, platform selection and speculative code recovery are not reliable for the
mapped Baby Pac-Man MC6809 image. It was not added to `make decompile-vidiot`, and the
persistent Ghidra project was not modified.

The isolated run found some real code candidates, but it also classified verified
pointer, text, graphics and lookup-table data as instructions before terminating with
an address-overflow exception. Coverage therefore increased without trustworthy
code/data classification.

## Evaluated software

The evaluation used the upstream
[Heuristic Code Finder](https://github.com/fletto2/ghidra-heuristic-codefinder)
commit
`4ad3da7a3f15fee743d56abaa173585ee6535757`. Its own README labels the project
pre-alpha and lists testing on 68000, Z80, 6502, ARM, MIPS, PowerPC, SH-2 and WE32100;
MC6809 is not in that tested list.

The unmodified Java source compiled successfully against Ghidra 12.0.4 with Temurin
JDK 21.0.10: 29 class files, zero compilation errors and 12 deprecation/removal
warnings from the extension's use of an older comment API. The supplied shell build
stopped only because the host lacks the `zip` command, so classes were staged directly
under a temporary XDG directory. This packaging issue did not block evaluation.

The temporary source archive SHA-256 was
`c8895c7dc35506408391197d5ae2025deece405904a3a98119e3555cfbd4f5ec`.
No third-party source, class, binary or Ghidra database is committed here. The small
`tools/ghidra/evaluation/EnableHeuristic.java` pre-script is retained as evidence of
how the analyzer was enabled, but it is not used by the normal pipeline.

## Compatibility findings

### First-memory-block assumption

`HeuristicCodeFinderAnalyzer.java` repeatedly treats `memory.getBlocks()[0]` as the
ROM. Its MC6809 vector scan specifically reads vectors relative to the end of that
block. In the verified Vidiot map the first block is the `$0000-$1FFF` MPU latch
window; executable ROM is `$8000-$FFFF`.

The result was observable rather than hypothetical:

- the extension reported **0 vector entry points**, despite the seven seeded MC6809
  vector targets already present in the project;
- it inferred that ROM should move from `$0000` to `$8000`;
- the attempted move failed because the correct mapped blocks already occupy the
  destination.

Changing the verified memory map to accommodate this assumption would make the model
less accurate and was not done.

### Wrong generated Baby Pac-Man platform

The included `data/platforms/mame/pinball/babypac.xml` describes CPU `6800` and the
MPU's `$0000-$7FFF` layout, not the MC6809 Vidiot map. The combined 32 KiB Vidiot
image also did not match the extension's individual-ROM SHA-1 database.

Automatic detection considered 25 nominally compatible candidates and selected the
unrelated `truco` platform at 73%. The next candidates included `taf_p2` and
`saiyugoub2`. Platform-specific results from this selection cannot be accepted as
Baby Pac-Man evidence.

### Data handling and MC6809 fit

The extension's `dataRegions` set is an internal exclusion set, not a mechanism that
creates Ghidra data definitions. The tested run added no graphics, lookup-table,
text-string, pointer-table or other structured-data definitions.

Its speculative recovery can accept a decoded region with no outgoing targets, and
its prologue scan advances by at least two bytes even when the processor alignment is
one byte. Those choices are risky on variable-length MC6809 code mixed densely with
graphics and tables. The extension also permits clearing short instruction islands;
this was another reason to keep testing isolated.

## Bounded isolated evaluation

The Prompt 0008 project and artifacts were copied under `/tmp`. One actual extension
run was made against the copied project. The verified seeding and control-flow
correction scripts were applied, followed by the normal exporter. The original
persistent project was never opened by this evaluation.

The analyzer reached reference tracing, added speculative instructions, then raised:

```text
Address Overflow in add: fffe 0x2
```

This occurred while tracing forward past the top of the 16-bit address space. Ghidra
continued with later analyzers and saved the temporary project, so the resulting
classification was measured rather than treated as a successful run.

## Before and after

| Metric | Prompt 0008 baseline | Isolated heuristic run | Change |
|---|---:|---:|---:|
| Discovered functions | 111 | 111 | 0 |
| Successful C exports | 111 | 111 | 0 |
| Failed C exports | 0 | 0 | 0 |
| Instruction bytes | 13,699 | 14,034 | +335 |
| Defined-data bytes | 801 | 801 | 0 |
| Unclassified bytes | 18,268 | 17,933 | -335 |
| Newly defined instruction starts | 0 | 148 | +148 |
| Newly defined functions | 0 | 0 | 0 |
| New interrupt handlers | 0 | 0 | 0 |
| New structured-data definitions | 0 | 0 | 0 |

The extension itself ran for 3.993 seconds before the exception. Total analysis time
reported by the existing pipeline timer was 11.309569 seconds and export time was
5.065837 seconds. These timings describe the failed isolated run and are not a valid
incremental-pipeline performance result.

## Representative validation

All 148 new instruction starts were compared with the original bytes, the existing
reference inventory and F9DASM. The following groups provide decisive examples:

| Range | Bytes newly called code | Evidence | Classification |
|---|---:|---|---|
| `$8361-$8368` | 8 | Middle of four-word dispatch table `$83EB,$8369,$847A,$844B`, indexed from `$835F` | false positive: pointer data |
| `$8369-$83C6` | 94 | Coherent routine with internal branch, verified fixed calls and terminal `RTS`; second table target | credible code candidate, but no function created |
| `$8D81-$8D8D` | 12 | Data referenced at `$8D81`; bytes at `$8D88` begin ASCII `HIGH SCORE` | false positive: text/table data |
| `$9001-$9003`, `$9010-$9034` | 40 | Repeating sprite/bitmap-like values immediately before the verified alternate `RTI` entry at `$9036` | false positive: graphics data |
| `$BFA8-$BFAB` | 4 | Start of mask table `80 40 20 10 08 04 02 01`, indexed by `ANDA B,X` at `$BFA4` | false positive: lookup data |
| `$D43C-$D46B` | 48 | Repeating `00`, `FF`, `80`, `DB`-`DF` bitmap patterns with no incoming code flow | false positive: graphics data |
| `$E003` | 1 | `RTS` terminating the plausible routine beginning at `$E000` | credible code fragment |
| `$E013-$E015` | 3 | `JMP $E301`, directly called at `$849C` and `$84A8` | verified code thunk |

These representative regions alone establish **112 false-positive bytes** among the
335 additions (33.4%). They also establish 98 credible code bytes, including the
94-byte `$8369` routine. The remaining 125 bytes were not promoted to verified code:
many have table/graphics patterns, but this bounded evaluation does not claim a final
classification for every byte.

The `$8369` result shows why raw coverage is not sufficient: the extension exposed a
real candidate but began by disassembling eight bytes in the middle of its pointer
table, and did not create a function at the valid entry. The run discovered no new
verified jump-table definition, pointer definition, graphics definition, lookup-table
definition or string definition.

## Adoption outcome and limitations

The extension is build-compatible with this Ghidra version but not analysis-compatible
enough for the mapped Vidiot program. Permanent integration is rejected because:

1. it assumes the first memory block is ROM and consequently misses the real vectors;
2. its Baby Pac-Man platform file represents the wrong CPU board;
3. automatic platform detection selected an unrelated game;
4. at least one third of added instruction bytes are demonstrated data false positives;
5. it added no functions or structured data; and
6. it terminated with a 16-bit address-overflow exception before completing its passes.

No fork, patch or replacement finder was developed, as required by the assignment.
Generated C remains documentation only, and none of these emulator/static-analysis
results establish physical cabinet compatibility.

## Original preservation

The owner-supplied archive remains unchanged at SHA-256
`e9048fce81fb549e6bf9e8d8cedc72619b1f4f48cb5ea93f4b511aa5505cfb09`.
The prepared image used by the isolated copy remained
`78be881c35477f75d534e59b108a2954d580565b41b277818dc250e0b30c1f9e`.

## Recommended next task

Validate the `$835F` dispatch table and `$8369` routine in the normal pipeline using
explicit original-byte and incoming-reference evidence, then define only those proven
entries. Treat graphics, text, masks and other data as a separate evidence-led
classification task; do not infer either code or data from decodability alone.
