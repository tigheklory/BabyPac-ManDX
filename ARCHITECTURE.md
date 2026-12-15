# Architecture

## Production boundary

Baby Pac-Man DX changes Vidiot video ROM code and, only when needed, its separate
sound ROM. The original Bally MPU ROM and physical playfield control remain intact.
An optional, reversible ROM adapter may consolidate or expand video storage after
electrical validation; it is not part of the logical game architecture.

```text
physical switches -> Bally MPU (6800) <-> original latch/status protocol
                           |                         |
                 lamps and solenoids         Vidiot MC6809
                                                   |-- TMS9928A + 16 KiB VRAM -> CRT
                                                   `-- MC6803 + DAC -> audio
```

## Verified Vidiot address model

The following is verified against MAME's current `byvid.cpp` implementation and is
consistent with Bally schematic W-1283 revision C. Exact hardware decode aliases
still require a net-by-net schematic transcription and physical confirmation.

| MC6809 range | MAME behavior |
|---|---|
| `$0000-$1FFF` | MPU/video communication data read/write |
| `$2000-$2003`, mirrored through `$2FFF` | Vidiot MC6821 PIA U7 |
| `$4000-$4001`, mirrored through `$4FFF` | TMS9928A data/control ports |
| `$6000-$63FF`, mirrored through `$7FFF` | 1 KiB decode window backed by U13/U14 RAM |
| `$8000-$FFFF` | U9, U10, U11, U12: four 8 KiB program ROMs |

The schematic identifies two 1K-by-4-bit MCM2114 devices used in parallel, providing
one 1K-by-8-bit (1 KiB) RAM. This is consistent with MAME's 1 KiB window.

## Software layers

- `src/video/`: independently authored MC6809 source, once implementation begins.
- `src/sound/`: independently authored MC6803 source, only after sound analysis.
- `disassembly/`: reproducible annotations and symbols, never original binary dumps.
- `tools/`: hashing, assembly, patch generation, MAME launch, and future virtual MPU.
- `tests/`: protocol traces and scripted scenarios; test success is not hardware proof.
- `analysis/`: evidence, source provenance, hypotheses, and unresolved questions.
- `builds/`: ignored, sequential immutable outputs with manifests and hashes.
- `specs/semantic/`: versioned canonical ROM identity, profile inheritance and
  machine-readable semantic/map schemas.
- `tools/semantic/`: deterministic build, byte provenance, difference auditing and
  bidirectional address lookup.

## Build invariant

An authorized original ROM set is immutable input. Authored objects and explicit
patches are applied to copies in a new build directory. A build manifest records
source revision, input revision/hashes, build number, outputs, and test results.
Complete ROM images are never committed or distributed.

## Semantic build model

Immutable set-1 MC6809 CPU addresses are canonical identities. `stock`,
`classic_plus`, and `dx` share one semantic specification; Classic+ inherits stock,
and DX inherits Classic+. Generated mappings keep CPU program addresses, combined-
image offsets, socket member offsets, RAM/hardware/VRAM identities, and future device
address spaces distinct rather than treating every number as a generic address.

Every original and output byte must have explicit provenance. Unknown original bytes
remain `unchanged`; they are never inferred to be padding or free space. Fixed-size
changes require exact expected bytes, an authored source location, a feature ID and a
rationale. Any overlap, input hash mismatch, uncovered output, undeclared difference,
or currently unresolved relocation fails the build.

The version-1 map vocabulary reserves `relocated`, `re-encoded`, `modified`,
`replaced`, `removed`, `added`, `duplicated`, and `padding`, including one-to-one,
one-to-many and many-to-one relationships. Only unchanged copying and evidence-checked
fixed-size `modified`/`replaced`/`re-encoded` transformations are enabled in production
profiles today.

The MC6809 variable-layout stage ports Rastan's shift-table and semantic-target model.
It supports native branches, 16-bit absolute ROM operands, PCR indexed operands,
pointer/dispatch tables and fixed vectors, but only with an explicitly complete reference
manifest. RAM, hardware and VRAM operands are separate target spaces and are preserved.
The stage is fixture-validated but not production-enabled: current original-ROM analysis
does not prove every reference, and 17,990 bytes remain unclassified. Any unresolved
reference, branch overflow, moved vector location or incomplete manifest rejects the
layout.

The Prompt 0019 SAT-accessor experiment is the first bounded exception to the broad
original-ROM gate. It automatically correlates every raw 16-bit target in one verified
range with Ghidra xrefs and MC6809 opcodes, permutes only that complete range, repairs
the matched references, and re-encodes the original per-member checksum metadata. It is
an isolated experimental profile; `stock`, `classic_plus`, and `dx` remain unchanged.
