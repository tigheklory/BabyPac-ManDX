# Prompt 0015 — Semantic ROM remapper foundation

## Result

The repository now has a deterministic, fail-closed semantic build for the original
set-1 Vidiot image. `stock`, `classic_plus`, and `dx` are separate profiles sharing one
specification. At this foundation stage all three reproduce U9-U12 and the combined
`$8000-$FFFF` image byte-for-byte.

This assignment did not change gameplay, graphics, sound, startup behavior, or any ROM
byte. Generated ROMs and provenance artifacts remain ignored local files.

## Evidence and canonical identity

The builder reuses the verified archive identity and U9-U12 order already established
by `tools/analysis/prepare_protocol_disassembly.py` and
`analysis/roms/manifest.json`:

| Socket | Archive member | Immutable CPU range | Combined offset | Size | SHA-256 |
|---|---|---:|---:|---:|---|
| U9 | `891-16-u09.764` | `$8000-$9FFF` | `$0000` | 8,192 | `b80e79a5661d4cef39d6956d216b47646814a79d0e1aff111033681b91cc9810` |
| U10 | `891-11-u10.764` | `$A000-$BFFF` | `$2000` | 8,192 | `ec0986073df17adcb9a38a77a9d5e7a8294def9b0144adaa14942335a145e379` |
| U11 | `891-05-u11.764` | `$C000-$DFFF` | `$4000` | 8,192 | `dbf6327e882b3c764225c09fa4ab1f5a783ab7cda87da0eba0f2be8e3d0a9852` |
| U12 | `891-06-u12.764` | `$E000-$FFFF` | `$6000` | 8,192 | `3addad9cbcdc90534633bb4c18bd84795d370b4b5451166d448037f0663e04dc` |

The source archive SHA-256 is
`e9048fce81fb549e6bf9e8d8cedc72619b1f4f48cb5ea93f4b511aa5505cfb09`.
The canonical 32 KiB concatenation is U9, U10, U11, U12 and has SHA-256
`78be881c35477f75d534e59b108a2954d580565b41b277818dc250e0b30c1f9e`.
The archive hash, each member hash, member size, layout, combined size and combined hash
are checked before a build can proceed.

Canonical semantic identity is the tuple of ROM revision/hash, CPU, address space and
immutable original CPU address. Combined offsets and individual socket offsets are
recorded as separate file-location fields. RAM, hardware registers, VRAM, sound CPU
addresses and file offsets are not aliases of MC6809 program addresses.

## Rastan implementation inspected and lessons reused

The following implementation in `/home/tighe/projects/rastan-genesis` was inspected:

- `specs/rastan_direct_remap.json`: spec-driven copy and transformation policy;
- `specs/relocations.json`: explicit rule/provenance policy;
- `tools/translation/postpatch_startup_rom.py`: raw segment emission, overlay/slicing,
  final interval construction and hard coverage checks;
- `build/rastan-direct/address_map.json`: generated, complete segment artifact;
- `docs/design/Cody_address_map_artifact_implementation.md`: emission-point and
  regression guarantees.

The applicable ideas are reused locally: transformations originate in one versioned
specification, mappings are emitted as the transformation is applied, a final audit
requires complete gap-free/non-overlapping coverage, original-byte evidence accompanies
patches, and generated maps are build artifacts rather than hand-edited research notes.

Baby Pac-Man's implementation is intentionally smaller and stricter. It has no runtime
or import dependency on the Rastan tree. It does not copy Rastan's 68000 relocation
logic, Genesis wrapper/padding model, hard-coded build counts, or postpatch pipeline.
Unlike the Rastan generator's valid Genesis-only padding behavior, unknown Baby Pac-Man
bytes stay mapped to their original bytes and are never automatically treated as free
space or padding.

## Files and architecture

- `specs/semantic/vidiot_set1.json`: canonical identity, four members, profile graph,
  transformation vocabulary and relocation gate.
- `specs/semantic/schema/semantic_spec_v1.schema.json`: machine-readable input schema.
- `specs/semantic/schema/generated_address_map_v1.schema.json`: machine-readable map
  schema.
- `tools/semantic/rom_remapper.py`: build, audit, provenance, deterministic validation
  and lookup CLI.
- `tests/test_semantic_remapper.py`: independent synthetic-ROM tests.
- `tests/fixtures/semantic/lookup_map.json`: isolated all-classification/cardinality
  lookup fixture; it contains no original game data.

The implementation uses only the Python standard library. A future fixed-size
replacement may name a hash-pinned file produced by LWASM, while inline hex is supported
for small authored replacements. The current empty profiles invoke neither LWASM nor any
other assembler.

## Build profiles

| Profile | Inheritance | Implemented contents |
|---|---|---|
| `stock` | none | Independently preserved, byte-identical original set-1 image |
| `classic_plus` | `stock` | Empty; reserves future Namco-derived ghost movement and native TMS ghost colors |
| `dx` | `classic_plus` | Empty; reserves the full enhancement profile |

Profile inheritance is resolved before transformation validation. Cycles, unknown
parents and duplicate replacement IDs fail. The stock profile remains an independent
canonical output; a future selector must not regenerate stock from an enhanced profile.

## Semantic specification and generated maps

The input schema version is `bpdx.semantic-spec.v1`. Each fixed replacement requires:

- stable ID and semantic symbol;
- `modified`, `replaced`, or `re-encoded` classification;
- feature ID and rationale;
- explicit original and destination CPU/address-space ranges;
- exact original bytes as a precondition;
- an inline or file-backed replacement source, with a complete file hash for file
  sources.

The generated map schema version is `bpdx.generated-address-map.v1`. Every mapping has
original and destination endpoints (either can be `null`), a stable symbol,
classification, cardinality, feature and rationale. The format supports:

- `unchanged`, `relocated`, `re-encoded`, `modified`, `replaced`, `removed`, `added`,
  `duplicated`, and `padding`;
- one-to-one, one-to-many and many-to-one relationships;
- original/destination ranges and interior-address resolution;
- original-byte preconditions and replacement source provenance;
- profile, source commit, specification hash, input hash and output hash.

Forward and reverse maps are emitted separately so consumers need not infer direction.
The fixture proves added and removed endpoints, duplicated forward results, ambiguous
many-to-one reverse results, and all nine classifications. These schema capabilities do
not imply that the v1 builder can safely execute every transformation.

## Generated local artifacts

Each profile directory under `artifacts/semantic/` contains:

- `video_8000.bin`: combined 32 KiB result;
- `roms/891-16-u09.764` through `roms/891-06-u12.764`: correct 8 KiB socket split;
- `forward_map.json` and `reverse_map.json`: complete range maps;
- `byte_provenance.jsonl`: one deterministic record for every output byte, including
  original source and socket/file offsets;
- `differences.json`: machine-readable changed ranges and byte values;
- `audit.txt`: human-readable hashes and coverage summary;
- `manifest.json`: specification/profile/source identity, profile ancestry, hashes,
  coverage and hashes of every other artifact.

`artifacts/semantic/validation_summary.json` records the all-profile validation. These
files are excluded from Git because they include complete original/derived ROM bytes or
generated material.

## Commands

Build individual profiles:

```sh
make semantic-stock
make semantic-classic-plus
make semantic-dx
```

Run the fixture suite, build all profiles twice and compare all artifacts:

```sh
make semantic-validate
```

Direct CLI equivalents include:

```sh
python3 tools/semantic/rom_remapper.py build --profile stock
python3 tools/semantic/rom_remapper.py validate
python3 tools/semantic/rom_remapper.py lookup \
  --map artifacts/semantic/classic_plus --direction forward --address 0x8123
python3 tools/semantic/rom_remapper.py lookup \
  --map artifacts/semantic/classic_plus --direction reverse --address 0x8123
```

The lookup result reports the containing semantic range, offset inside it, mapped
address, classification, cardinality and ambiguity. Range end addresses are exclusive.

## Implemented audit guarantees

The build fails before publishing a profile if any of these conditions occurs:

- archive, member, combined-image, or file replacement-source hash mismatch;
- incompatible CPU/address-space identity;
- a member range/gap/order/size mismatch;
- a replacement outside ROM or crossing a member boundary;
- overlapping replacements;
- original-byte precondition failure;
- replacement length mismatch;
- non-in-place or length-changing transformation;
- input or output coverage gap/overlap;
- changed output byte not owned by a declared replacement;
- byte difference inside an `unchanged` mapping;
- non-deterministic repeated artifact generation.

The builder stages artifacts and publishes the profile directory only after all checks
pass. No timestamp or output-directory path enters generated data, so identical spec,
input and source-commit identity produce identical artifacts.

## Validation results

The isolated suite has four test methods covering deterministic no-op builds, member
splitting, a real changed-byte audit, evidence preconditions, failure modes, and address
lookup. It passed:

```text
Ran 4 tests
OK
```

The actual owner-supplied set-1 validation passed for all three profiles:

| Measurement | `stock` | `classic_plus` | `dx` |
|---|---:|---:|---:|
| Input bytes accounted | 32,768 | 32,768 | 32,768 |
| Output bytes accounted | 32,768 | 32,768 | 32,768 |
| Changed bytes | 0 | 0 | 0 |
| Replacement ranges | 0 | 0 | 0 |
| Combined output SHA-256 | `78be881c…c1f9e` | `78be881c…c1f9e` | `78be881c…c1f9e` |
| Four members byte-identical | yes | yes | yes |

All generated artifacts matched a second build byte-for-byte. The archive SHA-256 was
the same before and after validation. The synthetic tests also proved rejection of
overlap, incorrect expected bytes, out-of-range replacement, incompatible archive hash,
unresolved relocation and an undeclared changed output byte.

## Implemented versus planned

Implemented now:

- verified no-op production builds and four-way splitting;
- fixed-size in-place replacements with byte evidence;
- complete one-to-one production maps;
- complete per-byte provenance/difference auditing;
- generic bidirectional lookup for all schema classifications/cardinalities;
- deterministic all-profile validation.

Planned, not implemented:

- variable-length MC6809 relocation;
- discovery or rewriting of absolute, indexed, PC-relative, branch, vector, pointer-table
  and computed references affected by movement;
- branch-range repair, trampoline allocation, code/data distinction and linker symbol
  integration;
- any claim that an unclassified original byte is free space;
- gameplay, ghost AI, graphics, sound or startup-menu changes;
- a searchable HTML explorer over symbols, maps, provenance and differences;
- One ROM bank layout/startup selection;
- coordinated Vidiot/U29 sound-ROM selection.

Prompt 0017 added a fixture-validated MC6809 variable-layout engine using Rastan's shift-
table model. Production profiles remain gated until an original-range reference inventory
is complete. See `0017_MC6809_SEMANTIC_REMAPPER_PORT.md`. The schema's `relocated`,
`added`, `removed`, `duplicated`, `padding`, one-to-many and many-to-one concepts remain
available, but only evidence-manifested transformations may become executable.

## Recommended next assignment

Add a narrow LWASM object/section ingestion stage for one synthetic MC6809 fixture only:
emit symbols and relocations into the semantic map, prove branch and absolute-reference
failure handling, and keep all production profiles empty. This establishes the reference-
repair contract before any real gameplay code or free-space decision is attempted.
