# Prompt 0019 — First real original-ROM relocation

## Result

The bounded original-ROM relocation succeeds. The complete original Vidiot accessors
were reordered exactly as requested, without changing either routine's instruction
sequence:

| Semantic identity | Original range | Destination range | Size |
|---|---:|---:|---:|
| SAT/VRAM read | `$BC5B-$BC65` | `$BC64-$BC6E` | 11 bytes |
| SAT write | `$BC66-$BC6E` | `$BC5B-$BC63` | 9 bytes |

`$BC6F` and every byte outside the bounded `$BC5B-$BC6E` layout remain at their
original physical addresses, except for automatically re-encoded references and the
U10 checksum byte required by the original reset self-test. The experimental combined
image SHA-256 is
`9a107ec0f255196cc488474ab1b9c6dec551da576fecf4d538539fdf60b4ad6a`.

This experiment is deliberately separate from `stock`, `classic_plus`, and `dx`.
`make semantic-validate` reconfirmed that all three production profiles still reproduce
the canonical image byte-for-byte.

No Prompt 0018 files, ledger entry, commit, or partial work were present when this
assignment began. No inferred 0018 work was created or discarded.

## Rastan isolation

No command was executed in or against `/home/tighe/projects/rastan-genesis`, no module
was imported from it, and no Rastan file was modified. Prompt 0019 extends only the
already copied and adapted BabyPacManDX relocation implementation from Prompt 0017.

## Original instruction evidence and boundaries

The canonical set-1 image SHA-256 is
`78be881c35477f75d534e59b108a2954d580565b41b277818dc250e0b30c1f9e`.
Original F9DASM instructions and direct byte inspection agree:

```text
BC5B  97 01       STA  $01
BC5D  86 1B       LDA  #$1B
BC5F  97 01       STA  $01
BC61  12          NOP
BC62  12          NOP
BC63  96 00       LDA  $00
BC65  39          RTS

BC66  D7 01       STB  $01
BC68  C6 5B       LDB  #$5B
BC6A  D7 01       STB  $01
BC6C  97 00       STA  $00
BC6E  39          RTS

BC6F  C1 80       CMPB #$80       ; next, unrelated routine
```

Both accessors end in `RTS`, so there is no fall-through into either neighbor. Ghidra
also identifies conventional entries at `$BC5B` and `$BC66`; no additional entry point
inside either range was found. The original bytes are:

- read: `9701861B97011212960039`;
- write: `D701C65BD701970039`.

The relocated F9DASM spot-check is generated as
`relocated_sat_f9dasm.asm`. It confirms write instructions at `$BC5B-$BC63` and read
instructions at `$BC64-$BC6E`, including their original `RTS` instructions. Since the
instruction sequences are copied unchanged, their per-call execution timing is
unchanged; only their physical addresses and callers' encoded targets differ.

## Reusable bounded block reordering

`reorder_blocks()` in `tools/semantic/mc6809_relocator.py` implements a reusable,
fail-closed permutation of adjacent bounded blocks. It requires:

- exact original-byte preconditions for every block;
- non-overlapping, gap-free source intervals;
- non-overlapping, gap-free destination intervals;
- identical source and destination bounded regions;
- in-image source and destination ranges;
- exact block-byte preservation at each destination;
- unchanged bytes before and after the bounded region.

Interior semantic addresses translate by retaining their offset within the moved
block. Unit tests cover both block starts and interiors and reject wrong bytes, gaps,
overlaps, and unequal layouts. The experiment specification is
`specs/semantic/experiments/0019_sat_accessor_swap.json`.

## Automatically discovered affected references

The builder does not contain a hand-written caller list. It discovers references by
combining three independent views of the canonical 32 KiB image:

1. a byte-by-byte, big-endian scan for every 16-bit value in `$BC5B-$BC6E`;
2. Ghidra's `xrefs.tsv`, including reference type and source address;
3. the original instruction byte immediately before each operand, constrained here to
   supported MC6809 `JSR extended` (`$BD`) and `JMP extended` (`$7E`).

Every raw occurrence must match exactly one Ghidra reference. Every Ghidra reference
into the bounded region must match one raw occurrence. A Ghidra data reference at the
word itself is supported as a pointer; none exists in this case. Computed references
into the moved region, overlapping repairs, ambiguous matches, unsupported encodings,
or unmatched raw/Ghidra evidence reject the build.

Actual inventory:

| Item | Count |
|---|---:|
| Raw 16-bit occurrences in the moved original range | 197 |
| Matching Ghidra references | 197 |
| `JSR extended` / unconditional calls | 195 |
| `JMP extended` / unconditional jumps | 2 |
| References to original read entry `$BC5B` | 36 |
| References to original write entry `$BC66` | 161 |
| Pointer-table entries | 0 |
| Interior targets | 0 |
| Computed references into the range | 0 |
| Ambiguous or unresolved affected references | 0 |

The two jumps are the public thunks `$A016 -> $BC66` and `$A019 -> $BC5B`.
Reference sources span `$A016-$BC50`. All 197 instructions are retained under their
immutable original semantic identities and classified `re-encoded`; their destination
targets are write `$BC5B` and read `$BC64` respectively. Only the low operand byte
changes because every old and new target remains on page `$BC`.

The global Ghidra export contains 32 computed control-flow references, but none targets
the bounded region. This proves the complete set of statically encoded references under
the recorded evidence. It does not turn unknown ROM into free space or claim that
Ghidra has classified the rest of the program.

## Original ROM checksum self-test

The first MAME attempt reached the original failure loop at `$E04D`. Instruction
analysis identified the reason rather than masking it:

- `$E032-$E06D` follows the member links stored at header offset `$0D`;
- header offset `$0C` contains `$20`, selecting 32 pages (8 KiB);
- `$E040-$E04C` adds every byte and then uses `INCA`; success therefore requires an
  8-bit member sum of `$FF`;
- all four canonical members sum to `$FF`;
- block reordering plus reference repair changed U10's sum to `$58`.

The reusable experimental builder now validates every original member's `$FF` sum and,
only for an affected member, re-encodes its header compensation byte at offset zero.
For U10 this is `$A000: $08 -> $AF`, restoring the sum to `$FF`. The byte is classified
`re-encoded` as `ROM_MEMBER_CHECKSUM_U10` and recorded separately in
`integrity_repairs.json`. This is original integrity metadata, not a gameplay change.

## Audit and provenance

The output accounts for all 32,768 original and destination bytes with a unique
forward and reverse mapping. The physical difference count is 214:

- 197 changed low operand bytes in automatically repaired references;
- 16 changed physical byte positions caused by swapping unequal 11- and 9-byte blocks;
- 1 U10 checksum compensation byte.

There are 197 reference-repair records, one integrity-repair record, 198 `re-encoded`
map ranges, and two `relocated` block ranges. All non-re-encoded bytes were compared
against their original byte at their mapped destination. There are zero unaccounted
differences, gaps, overlaps, ambiguous reverse mappings, or unresolved affected
references. `$BC6F` is explicitly audited unchanged.

Only U10 changes:

| Socket | Output SHA-256 | Result |
|---|---|---|
| U9 | `b80e79a5661d4cef39d6956d216b47646814a79d0e1aff111033681b91cc9810` | original |
| U10 | `1565f8208626e820d9e7698ca9623665052fe5157dbde7bcb0d098662a7b7ff5` | relocated |
| U11 | `dbf6327e882b3c764225c09fa4ab1f5a783ab7cda87da0eba0f2be8e3d0a9852` | original |
| U12 | `3addad9cbcdc90534633bb4c18bd84795d370b4b5451166d448037f0663e04dc` | original |

The original archive remained unchanged at SHA-256
`e9048fce81fb549e6bf9e8d8cedc72619b1f4f48cb5ea93f4b511aa5505cfb09`.
Two complete builds made with the same source-commit value produced identical artifact
trees.

## MAME validation

MAME 0.276 ran the stock and relocated images through the same 6,200-frame scenario.
The Lua driver used named authentic inputs: Coin 1, 1 Player Start, then right, up,
left, and down joystick holds. Gameplay state was sampled for frames 4,870-6,200.

The two 1,331-frame traces were byte-identical, including all Vidiot RAM
`$6000-$603B`. That range includes the live, SAT-mirrored Y/X fields at
`$6017/$6018`, `$601B/$601C`, `$601F/$6020`, and `$6023/$6024`. Actors became active
at frame 4,947. The four ghosts occupied 352, 312, 196, and 176 distinct coordinate
pairs, respectively. This verifies identical observed sprite position and movement
state during actual maze gameplay in MAME. The trace SHA-256 for both images is
`7bbe30db2d3c284a3755e8da30c6ca93bbe708ba10d131be78f5ca79cb7d6df3`.

Run the automated comparison with:

```sh
./tools/mame/validate_0019.sh
```

This emulator result is not a substitute for Tighe's visual gameplay test and does not
establish physical cabinet compatibility.

## Build, artifacts, and manual test

Build the experimental set:

```sh
make semantic-relocation-0019
```

Generated, ignored artifacts are under:

```text
artifacts/semantic/experiments/0019-sat-accessor-swap/
```

Important files include `roms/` (U9-U12), `mame-roms/babypac.zip`,
`video_8000.bin`, forward/reverse maps, per-byte JSONL provenance, differences,
reference inventory, reference repairs, checksum repair, audit, manifest, and the
relocated F9DASM spot-check.

Tighe can visually play the relocated set with:

```sh
BPDX_ROMPATH="$PWD/artifacts/semantic/experiments/0019-sat-accessor-swap/mame-roms" \
  BPDX_SET=babypac ./tools/mame/run.sh
```

MAME reports the expected U10 checksum warning because its database describes the
unmodified commercial member. The builder's independent audit and the original ROM's
own additive startup test both pass.

## Limits and next task

- This proves one bounded original-code permutation, not unrestricted relocation of all
  17,990 still-unclassified original bytes.
- No pointers or interior entries happened to target these accessors; the engine path
  supports and tests interior translation but did not invent such references.
- Automatic promotion of overflowing relative branches, arbitrary computed-target
  inference, and general production-profile reflow remain unsupported.
- The experiment is emulator-tested only. Manual visual gameplay and later cabinet
  testing remain required.

The next narrow assignment should have Tighe first complete the documented manual MAME
play test. After that, select a second small, independently verified routine group with
at least one interior or table reference, build the same bounded evidence inventory,
and exercise those already supported repair paths without enabling broad production
reflow.
