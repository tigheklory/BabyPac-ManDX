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

The schematic identifies two MCM2114 devices (2 KiB total physical RAM). MAME's
present map exposes a 1 KiB window; this discrepancy is an explicit research item,
not a conclusion that either source is wrong.

## Software layers

- `src/video/`: independently authored MC6809 source, once implementation begins.
- `src/sound/`: independently authored MC6803 source, only after sound analysis.
- `disassembly/`: reproducible annotations and symbols, never original binary dumps.
- `tools/`: hashing, assembly, patch generation, MAME launch, and future virtual MPU.
- `tests/`: protocol traces and scripted scenarios; test success is not hardware proof.
- `analysis/`: evidence, source provenance, hypotheses, and unresolved questions.
- `builds/`: ignored, sequential immutable outputs with manifests and hashes.

## Build invariant

An authorized original ROM set is immutable input. Authored objects and explicit
patches are applied to copies in a new build directory. A build manifest records
source revision, input revision/hashes, build number, outputs, and test results.
Complete ROM images are never committed or distributed.
