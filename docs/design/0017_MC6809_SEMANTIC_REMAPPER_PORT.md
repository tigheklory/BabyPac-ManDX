# Prompt 0017 — Port Rastan's semantic remapper to MC6809

## Result

Rastan's proven shift-table model now has a native MC6809 implementation inside
BabyPacManDX. The port performs evidence-checked variable-length replacement, computes
the resulting layout, automatically repairs every reference in an explicitly complete
manifest, retains original semantic address identities, and emits complete forward/
reverse maps and per-byte provenance.

The implementation is validated on a 256-byte LWASM-authored executable MC6809 fixture
with both expansion and contraction. The relocated output is byte-identical to a second,
independently authored LWASM source expressing the expected final layout. F9DASM confirms
the repaired output remains native MC6809 instructions.

The production `stock`, `classic_plus`, and `dx` profiles remain byte-identical. No
original routine was moved because current original-ROM evidence does not establish a
complete reference inventory. This is a deliberate fail-closed boundary, not a missing
free-space assumption.

## Rastan protection and assignment-history evidence

`/home/tighe/projects/rastan-genesis` was treated as read-only. No Rastan build or script
was run. At the start of Prompt 0017 its HEAD was
`5e3f8237e5d21cece95d1d52a807466e4c7a8a47`. Its worktree already contained unrelated
graphics-editor changes from concurrent work. None of the four inspected remapper files
was dirty.

The inspected file hashes were:

| Rastan file | SHA-256 at Prompt 0017 start |
|---|---|
| `tools/translation/shift_table_patcher.py` | `012e5633639e7d08a7f73e22128d6cf5d1201c3d3c7150005cdc8ae162cd56eb` |
| `tools/translation/postpatch_startup_rom.py` | `7850fdfad0099d824e21e551d4c895fc0aa233697e4448a61eb576f8d84383cf` |
| `specs/rastan_direct_remap.json` | `dea9d49aea9db4cabfed07c3709c8c1aa508b4d49d234cbf9485afd32e2357cd` |
| `specs/relocations.json` | `6fcf00721a36550628f3b92604525660646f5831a1939b8b88e8fe841920147a` |

Available evidence for earlier assignments:

- Prompt 0015 did not modify Rastan. The recorded tool history contains read-only
  `rg`, `sed`, and Git inspection calls against Rastan; the Prompt 0015 commit
  `16d8878` contains only BabyPacManDX paths.
- No Prompt 0016 assignment, ledger entry, commit, or partial BabyPacManDX work was
  present when Prompt 0017 began. There is therefore no evidence that an assignment
  0016 ran or modified Rastan. This report does not attribute the pre-existing unrelated
  Rastan worktree changes to any Baby Pac-Man assignment.
- Prompt 0017 did not modify or revert any Rastan file. The named file hashes and Rastan
  HEAD are checked again at completion.

## Code copied and adapted

The port records its source provenance in `tools/semantic/mc6809_relocator.py`. The
following processor-independent functions were copied structurally from Rastan's
`shift_table_patcher.py` and adapted from zero-based 68000 file offsets to immutable
MC6809 CPU addresses:

| Rastan function | Baby Pac-Man port | Adaptation |
|---|---|---|
| `build_shift_table` | `build_shift_table` | CPU-base translation, overlap/range checks, stable semantic metadata |
| `new_offset` | `new_offset` | Same accumulated-delta layout rule |
| `accumulated_shift_before` | `accumulated_shift_before` | Same strict-before semantic target rule |
| `new_target_offset` | `new_target_offset` | Same replacement-entry identity behavior |
| `apply_replacements` | `apply_replacements` | CPU-addressed splice operation and typed replacements |

Rastan's explicit table passes and `apply_shift_table` orchestration were adapted as:

| Rastan implementation | MC6809 implementation |
|---|---|
| `fix_relative_branches` / `fix_declared_relative_branches` | MC6809 `branch8` and `branch16`, including BRA/BSR/Bcc, LBRA/LBSR and long conditional forms |
| `fix_absolute_longs` | Explicit native 16-bit MC6809 extended/immediate ROM operands |
| `fix_word_displacement_jump_tables` | Signed 16-bit base-relative dispatch tables |
| `fix_absolute_long_pointer_tables` | Big-endian 16-bit pointer and dispatch tables |
| fixed vector restoration/finalization | Fixed-address 16-bit MC6809 vector tables with relocated targets |
| `apply_shift_table` pass order | `relocate_image`: verify, splice, fixed-range gate, repair, map, coverage audit |

Rastan `postpatch_startup_rom.py` interval slicing, mapping finalization, replacement
provenance and total-coverage invariants were inspected. Baby Pac-Man retains the 0015
domain-specific map schema, but now feeds it authoritative variable-layout segments from
the common shift table. Genesis wrappers, 68000 absolute-long scanning, Genesis vectors,
headers, checksums and WRAM rebasing were not copied because they are not applicable.

## Native MC6809 reference support

The versioned schema is
`specs/semantic/schema/mc6809_relocation_v1.schema.json`. Supported reference records:

- signed 8-bit BRA/BSR/conditional branches;
- signed 16-bit LBRA/LBSR/long conditional branches;
- explicit 16-bit ROM operands, including JSR/JMP/loads/address constants;
- 8-bit and 16-bit PCR indexed operands, including indirect PCR postbytes;
- absolute 16-bit ROM pointer tables;
- absolute and base-relative dispatch tables;
- fixed-location MC6809 vector tables;
- explicit RAM, hardware and VRAM targets that are verified and preserved unchanged.

Every instruction reference includes exact original instruction bytes and its semantic
target. Every table includes an explicit target list. The engine validates the old
encoding before calculating the new encoding. It does not scan arbitrary byte patterns
and call them pointers.

Variable relocation is accepted only when `reference_inventory_complete` is true and
non-empty evidence provenance is present. This assertion is justified for the authored
fixture because its labels and all references are known. It is false for the original
ROM today.

## Fixture layout and validation

Fixture source:

- `tests/fixtures/semantic/mc6809_relocation_fixture.asm`
- `tests/fixtures/semantic/mc6809_relocation_expected.asm`
- `tests/fixtures/semantic/mc6809_relocation_fixture.json`

The original fixture occupies `$8000-$80FF`:

1. `$8018`: one NOP expands to three NOPs, delta `+2`.
2. Code and data through `$80DF` move by two bytes.
3. `$80E0-$80E2`: a three-byte instruction contracts to one NOP, delta `-2`.
4. The cumulative delta returns to zero before the fixed vector window
   `$80F0-$80FF`.

The fixture covers short/long branches, extended JSR, immediate ROM addresses, 8/16-bit
PCR operands, an absolute pointer table, a relative dispatch table, RAM and hardware
references, and eight vector entries.

Actual results:

| Measurement | Result |
|---|---:|
| Input/output size | 256 / 256 bytes |
| Input/output bytes accounted | 256 / 256 |
| Reference entries | 21 |
| Encodings repaired | 15 |
| Already correct because source and target moved equally | 4 |
| RAM/hardware references preserved | 2 |
| Fixed vectors verified | 8 |
| Input SHA-256 | `b4f1a50b1e8714e71f8d579dca46e35f8a3cf05e8eb8073405bcc3fa92b17d98` |
| Relocated SHA-256 | `167474f30dd47c020dcec08f88f7536620829ec46947eeb0c9355b45a747fb00` |
| Independent expected SHA-256 | `167474f30dd47c020dcec08f88f7536620829ec46947eeb0c9355b45a747fb00` |

Two complete artifact builds with the same source-commit value produced identical hashes
for every generated file. Eight unit tests now pass across the 0015 remapper and 0017
relocator. Failure tests prove rejection of a missing complete-inventory assertion,
vector movement, branch overflow, wrong original bytes, replacement overlap, wrong ROM
hashes, out-of-range destinations and undeclared differences.

The fixture is valid executable MC6809 code and is independently assembled/disassembled;
it was not executed in MAME because no Baby Pac-Man production image contains it. This
validation does not claim cabinet compatibility or runtime gameplay behavior.

## Commands and artifacts

Run the native relocation validation:

```sh
make semantic-relocation-validate
```

Refresh and audit original-ROM relocation readiness:

```sh
make decompile-vidiot
make semantic-relocation-readiness
```

Run all production and relocation validation:

```sh
make semantic-validate
```

Generated fixture artifacts are under
`artifacts/semantic/mc6809-relocation-fixture/`:

- `original.bin`, `relocated.bin`, and independently assembled `expected.bin`;
- LWASM listings/maps and F9DASM before/after listings;
- `forward_map.json`, `reverse_map.json`, `byte_provenance.jsonl`;
- `differences.json`, `reference_repairs.json`, `validation_report.json`;
- `audit.txt` and `manifest.json`.

All are ignored local artifacts. No original or generated ROM binary is committed.

## Original Vidiot relocation readiness

The refreshed local Ghidra 12.0.4 pipeline and F9DASM 1.83 reference were correlated to
the canonical image hash. Current evidence reports:

- 115 functions and zero decompilation failures;
- 13,966 classified instruction bytes;
- 812 classified data bytes;
- 17,990 unclassified bytes;
- 2,277 Ghidra cross-reference rows, including 29 computed jumps and 3 computed-call
  forms;
- eight fixed vector words at `$FFF0-$FFFF`, all targeting original ROM addresses.

`tools/semantic/audit_vidiot_relocation_readiness.py` records these values and leaves
`production_variable_relocation_allowed=false`. Ghidra xrefs do not prove every pointer
inside mixed or unclassified data, and F9DASM's linear decode is not sufficient evidence
to classify unknown bytes. No original relocation was attempted and no unknown byte was
treated as unused space.

The three production profiles still build deterministically and byte-identically. Their
semantic specification now distinguishes `engine_available=true` from
`production_enabled=false`.

## Remaining limitations

- The engine consumes an evidence manifest; it does not yet generate a complete manifest
  automatically from Ghidra/F9DASM.
- Short branches that overflow fail closed. Automatic promotion to long form would add a
  second layout change and requires an iterative fixed-point pass.
- Direct-page ROM operands require proven DP state and are not supported.
- Arbitrary computed targets, self-modifying code and undeclared mixed code/data tables
  are unsupported.
- Zero-length deletion is not yet executable; contraction must retain at least one
  replacement byte and provenance.
- Production profile ingestion and U9-U12 splitting of a genuinely reflowed 32 KiB image
  remain gated until a bounded original reference manifest is complete.
- The fixed `$FFF0-$FFFF` vector window means all earlier net expansion must be balanced
  by evidence-supported contraction or a future bank/adapter architecture. Unknown bytes
  cannot supply that contraction.
- Ghidra-generated C remains documentation only; production changes remain MC6809
  assembly.

## Recommended next assignment

Build a complete reference manifest for one bounded, already verified original function
and all crossing references to it—without moving it yet. Cross-check Ghidra xrefs,
F9DASM instructions, pointer tables and raw bytes, then run a relocation dry-run that
must either prove completeness or reject the move. Do not select free space or alter a
production profile until that bounded proof passes.
