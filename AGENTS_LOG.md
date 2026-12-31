# Engineering activity log

Append-only. Dates use America/New_York.

## 2026-12-12 — Prompt 0000 foundation

- Inspected `/home/tighe/projects/BabyPac-ManDX`; it contained only empty managed
  `.agents`, `.aws`, `.codex`, and `.git` mount points.
- Found the `.git` mount empty and read-only. Standard `git init` failed. Initialized
  persistent alternate metadata at `.git-local` and added a wrapper; migration to a
  normal `.git` remains blocked by the managed mount.
- Verified Debian 13 on WSL2 with WSLg, Git 2.47.3, Python 3.13.5, GCC 14.2.0,
  Make 4.4.1, CMake 3.31.6, Ninja 1.12.1, and MAME 0.276.
- Built LWTOOLS/LWASM 4.25 from the official release into ignored `.tools` storage.
- Checksum-verified GitHub CLI 2.107.0 and unpacked it into ignored `.tools` storage.
  `gh auth status` reported no authenticated hosts.
- System package installation was attempted but blocked by interactive sudo. Lua CLI,
  Java, Ghidra, and a 6803 assembler remain unavailable.
- Verified from Ghidra source that 12.2 includes `6809:BE:16:default`. Its language
  definition aliases external 6800/6801/6803 names to the 6809 specification, so true
  MC6803 decoding is not established and must not be assumed.
- Initial searches found no Baby Pac-Man set or alternate Windows MAME/Ghidra/LWASM.
  Tighe then supplied `roms/babypac.zip`; archive integrity and all seven members were
  verified, and MAME reported the set good. The archive remains untouched and ignored.
- Completed a five-second headless native-WSL MAME launch of `babypac` (exit success,
  average reported speed 749.26%). This is a boot baseline, not gameplay proof.
- Inspected current MAME `byvid.cpp` at commit
  `55479d2b9976f4116860f10cd951eeeda89597f9`, the Bally Baby Pac-Man service manual
  and Vidiot schematic W-1283 revision C, TI VDP documentation, and One ROM docs at
  commit `00cee160b74d8c6f850b4fa749c30c182f5e318d`.
- Downloaded the service manual to `/tmp` for read-only inspection; it was not copied
  into the repository.
- Created the repository policy, architecture, current-state, build, hardware,
  protocol, virtual-MPU, One ROM, game-design, ROM-manifest, and reference documents.
- Added environment, ROM-identification, assembly, MAME launch/debug/smoke, patch,
  packaging, and alternate-Git helper scripts.
- Did not modify any ROM, MPU code, physical hardware, or unrelated repository.
- Created local foundational commit `25b1e61` using the alternate Git metadata.
- The authenticated GitHub connector identified Tighe's login as `tigheklory` and found
  no existing `baby-pacman-dx` repository. The connector has no repository-create action,
  while the local GitHub CLI is unauthenticated; no remote was created and no push was
  attempted or claimed.
- Added `docs/design/ROM_BASELINE_VERIFICATION.md` at Tighe's request, documenting the
  owner-supplied set-1 archive, member hashes, MAME verification, smoke-test limits,
  revision coverage, and design consequences. No prompt ID was allocated.

## 2026-12-12 — Prompt 0001 original MPU/Vidiot protocol

- Re-verified `roms/babypac.zip` and all seven set-1 members before disassembly. The
  archive remained unchanged at SHA-256
  `e9048fce81fb549e6bf9e8d8cedc72619b1f4f48cb5ea93f4b511aa5505cfb09`.
- Built official F9DASM 1.83 source at commit
  `ba842910cab9b343cb299fe74380950f22f04b70` in ignored project-local storage.
  Java and Ghidra were absent but did not block MC6800/MC6809 disassembly.
- Generated full disassemblies only under `/tmp`; committed only compact annotated
  excerpts for original MPU initialization, queues, polling, transmit/receive,
  acknowledgment and dispatch, and Vidiot initialization, rings, status interrupt,
  transmit/receive, fast dispatch and sound selection.
- Verified the logical `$F0` MPU startup request and `$A0` Vidiot reply at MPU
  `$53A2-$53CC` and Vidiot `$8123-$8136`.
- Verified MPU one-byte slots `$0051/$0052`, periodic transport `$58BF-$5917`, and
  Vidiot 128-byte rings at runtime `$6130/$61B0` serviced by `$A120-$A198`.
- Determined that MPU `$58CB-$58D4` complements the logical byte's low nibble before
  the U10 A write. MAME 0.276 `u10_a_w` reverses that port polarity with `XOR $0F`,
  so the Vidiot reads the original logical value. The exact high-nibble physical net
  path remains to be transcribed and measured rather than inferred.
- Added MAME 0.276-compatible Lua API probing and transaction tracing. The tracer
  observes MPU U10/U11, Vidiot U7 and the latch window, and drives only authentic
  named switch inputs; it never writes invented bytes to CPU memory.
- Captured startup, coin/start, each isolated energizer, each isolated saucer and two
  saucer-prerequisite probes as bounded CSV evidence.
- Observed Rebounds produce logical `D0 A5`. Observed energizers 2 and 3 both produce
  logical `D1 A6 D1`, proving those two inputs are not distinguishable from those
  transactions alone. Energizers 1/4 and both saucers produced no event-correlated
  transaction in the tested state; this is bounded negative evidence.
- Could not reproducibly establish the original saucer-ready condition or return from
  pinball to video. No event byte or prerequisite was invented to fill that gap.
- Documented PIA settings, handshake state machines, command classes, verified ROM
  addresses, capture integrity hashes, unresolved questions, and the recommended
  authentic-state/cabinet-measurement follow-up in
  `docs/design/0001_MPU_VIDIOT_PROTOCOL.md`.
- Did not modify gameplay, implement a virtual MPU, touch cabinet hardware, or claim
  that emulator automation establishes physical compatibility.

## 2026-12-13 — Prompt 0007 automated Vidiot decompilation

- Read the existing project policy, Prompt 0001 protocol evidence, verified ROM
  preparation code, F9DASM annotations, build instructions and current repository
  state before changing the build.
- Evaluated `totekuh/ghidra-decomp` and `clearbluejar/ghidrecomp`. Selected native
  Ghidra headless because the installed API directly supports the required multi-vector
  seeding, Vidiot memory map, persistent annotations and parallel decompilation without
  an additional PyGhidra package.
- Added `make decompile-vidiot`, using the existing archive/member verification and
  temporary ROM preparation. The original archive remained unchanged at SHA-256
  `e9048fce81fb549e6bf9e8d8cedc72619b1f4f48cb5ea93f4b511aa5505cfb09`.
- Imported the prepared 32 KiB image at `$8000` as `6809:BE:16:default`, modeled the
  latch, U7 PIA, TMS9928A, mirrored RAM and ROM windows, and defined all eight vector
  words and targets.
- Marked hardware I/O blocks volatile. This was necessary for Ghidra C to retain both
  sound-selection port writes at `$8502` and all PIA/TMS writes at `$8091`.
- Added idempotent verified symbol/comment seeding. Existing user-defined primary
  symbols and non-empty comments are preserved in the ignored persistent Ghidra
  project on subsequent runs.
- Used Ghidra's `-max-cpu` analysis setting and `ParallelDecompiler`; validation used
  all 24 detected CPUs.
- Added convergence handling after observing first-pass discovery grow from 88 to 110
  functions on the next pass. A clean command now continues until two consecutive
  passes agree or fails after four passes.
- Clean validation stabilized at 110 functions: all 110 generated C successfully and
  none failed. Ghidra classified 13,699 instruction bytes, 801 defined-data bytes and
  18,268 unclassified bytes, totaling the 32,768-byte ROM.
- Measured final clean-pass analysis/export times of 12.153762/4.809151,
  5.621491/4.934889 and 4.087837/4.969431 seconds with the physical/mirrored RAM
  model; the clean command took 50.284 seconds end to end. A stable incremental
  command took 15.014 seconds.
- Spot-checked `$8091`, `$8123`, `$8502`, `$8A3A`, `$8A52`, `$A01F` and `$A120`
  against F9DASM and the existing original-instruction annotations. Recorded the
  known false indirect-call rendering of the `PULS PC` return idiom.
- Kept original ROMs, prepared images, complete F9DASM output, decompiled C, Ghidra
  databases, toolchains and logs out of Git. No gameplay or production ROM code was
  changed.

## 2026-12-13 — Prompt 0008 MC6809 control-flow analysis

- Preserved the Prompt 0007 main Ghidra project while testing corrections first in a
  separate project under `/tmp/bpdx-0008-flow-test.O6QV9S/`.
- Verified that installed Ghidra 12.0.4 models `PULS ... PC` with computed `goto` and
  models fixed extended `JSR`/`JMP` through computed SLEIGH flow operations.
- Determined that `$A03D-$BC5A` is an original 7,198-byte IRQ state machine ending in
  one `RTI`, not an incorrectly merged collection of conventional functions. It was
  not split.
- Added an exact-byte manifest for 19 verified `PULS ... PC` returns and the indirect
  reset-vector jump. The analysis fails on a byte mismatch rather than applying a
  rule to a different ROM.
- Added an idempotent post-analysis script that applies supported Ghidra flow
  overrides, classifies 482 fixed extended calls and 201 fixed extended jumps, and
  leaves indexed calls and jump tables computed.
- Corrected reference counts from 50/484 direct/computed calls to 532/1 and from
  135/229 direct/computed jumps to 336/29. Two computed-call-terminator references
  remain unchanged.
- Eliminated all 32 unrecovered-jumptable warnings, including false calls at `$8A50`
  and `$8A68`; total generated-C warning comments fell from 96 to 26.
- Ghidra discovered one additional evidence-supported function at `$9036`, a one-byte
  `RTI` alternate entry targeted by the `$8016/$801F` stubs. F9DASM's linear pass
  instead consumes `$3B` as the second byte of the instruction at `$9035`.
- Final stable results were 111 discovered and 111 successfully decompiled functions,
  zero failures, 13,699 instruction bytes, 801 data bytes and 18,268 unclassified
  bytes. `$A03D` remained 7,198 instruction bytes.
- The final one-pass incremental command took 13.638 seconds: 4.267935 seconds of
  analysis and 4.728943 seconds of export on this host.
- Re-verified the original archive remained unchanged at SHA-256
  `e9048fce81fb549e6bf9e8d8cedc72619b1f4f48cb5ea93f4b511aa5505cfb09`.
- Did not edit generated C, modify the installed Ghidra processor module, classify
  unknown bytes as code, analyze other CPUs, or change gameplay.

## 2026-12-13 — Prompts 0009/0010 automated code/data discovery

- Resumed the interrupted evaluation without repeating completed research and retained
  the authored `EnableHeuristic.java` as an isolated-evaluation helper.
- Evaluated upstream Heuristic Code Finder commit
  `4ad3da7a3f15fee743d56abaa173585ee6535757`, described upstream as pre-alpha.
- Compiled the unmodified source against Ghidra 12.0.4 and JDK 21.0.10: 29 class
  files, zero errors and 12 old-comment-API warnings. The supplied packaging script's
  missing `zip` command did not block direct temporary staging.
- Confirmed the extension repeatedly assumes `memory.getBlocks()[0]` is ROM. In the
  verified Vidiot map that block is the `$0000-$1FFF` MPU latch window, so its MC6809
  vector pass found zero entries and its attempted `$0000` to `$8000` relocation
  conflicted with the correct map.
- Confirmed the extension's generated `babypac.xml` describes the 6800 MPU map, not
  the MC6809 Vidiot. Automatic detection selected unrelated platform `truco` at 73%.
- Ran one bounded evaluation on a copy of the Prompt 0008 project. The persistent
  project was never modified.
- The extension ran 3.993 seconds, added 148 instruction starts covering 335 bytes,
  created no functions or structured-data definitions, and then failed while tracing
  `$FFFE + 2` with a 16-bit address-overflow exception.
- Temporary export totals were 111 functions, 111 successes, zero failures, 14,034
  instruction bytes, 801 data bytes and 17,933 unclassified bytes. Total measured
  analysis/export times were 11.309569/5.065837 seconds.
- Original-byte, reference and F9DASM comparison proved at least 112 of the added
  bytes were false-positive pointer, text, graphics or lookup-table instructions.
  It also identified 98 credible code bytes, principally the `$8369-$83C6` routine,
  but failed to create a function and began inside its pointer table at `$8361`.
- Rejected permanent integration. No extension fork, replacement finder, persistent
  project change, gameplay change, generated C edit or production-ROM change was made.
- Re-verified `roms/babypac.zip` remained unchanged at SHA-256
  `e9048fce81fb549e6bf9e8d8cedc72619b1f4f48cb5ea93f4b511aa5505cfb09`.

## 2026-12-13 — Prompt 0012 original ghost movement discovery

- Worked backward from the TMS9928A sprite attribute table accessors at `$BC5B` and
  `$BC66` to four verified four-byte ghost records at `$6015-$6024`.
- Identified record fields as direction, ten-byte maze-record index, native VDP Y
  and native VDP X. Verified direction values `$10/$20/$40/$80` as Y-/Y+/X+/X-
  and verified their opposite pairs in `$BC6F`.
- Located four duplicated movement blocks at `$AA81-$AE4E`, `$AE51-$B22C`,
  `$B22F-$B614` and `$B617-$BA95`, with maze entries `$AAA2`, `$AE98`, `$B29D`
  and `$B685`. Preserved them as labels inside the genuine `$A03D` IRQ function.
- Documented the shared direction helpers at `$BC6F`, `$BCBB`, `$BD15` and `$BDD2`,
  the maze pointer at `$603C`, shared position/route scratch at `$600A`, `$600B`,
  `$600F` and `$6010`, and the evidence boundary around unresolved mode semantics.
- Verified that speed is implemented with the video IRQ counter `$6002`, activity/
  slow flags `$6008`, per-ghost mode masks `$6012`, and one- or two-pixel updates;
  no per-record speed scalar exists in the four-byte actor records.
- Ran a bounded read-only MAME RAM observation using authentic coin, start and
  joystick inputs. It corroborated the record fields, direction effects, `$8028`
  maze pointer and sequential `$6008` release masks; `$6012` remained zero in the
  normal sample.
- Verified `$835F-$8368` as the five-entry setup dispatch to `$83EB`, `$8369`,
  `$847A`, `$844B`, `$844B`; confirmed `$8369-$83EA` is setup-state code rather
  than ghost movement.
- Added exact-value, instruction-overlap-safe `pointer16` support to the persistent
  Ghidra seed script. Tested on a copied project before updating the persistent one.
- Ran `make decompile-vidiot` to convergence: 115 functions, 115 successful C
  exports, zero failures, 13,966 executable bytes, 812 data bytes and 17,990
  unclassified bytes. Initial dispatch recovery converged in 48.158 seconds; final
  stable incremental validation took 17.550 seconds with 5.575694/5.633660-second
  analysis/export times.
- Briefly compared the historical Muncher Z80 listing. Its four 21-byte actor
  records and frame-driven position/target logic are a useful architectural lead,
  but no code, address, field or behavior was treated as equivalent proof.
- Corrected obsolete GitHub-repository and `.git-local` blockers in
  `CURRENT_STATE.md`: this project uses standard `.git`, has an existing `origin`,
  and tracks `origin/main`.
- Re-verified the original archive remained unchanged at SHA-256
  `e9048fce81fb549e6bf9e8d8cedc72619b1f4f48cb5ea93f4b511aa5505cfb09`.
- Did not modify gameplay, edit generated C, revive Heuristic Code Finder, classify
  unrelated unknown ROM, or claim emulator observations establish cabinet behavior.

## 2026-12-14 — Prompts 0013/0014 original ghost targeting

- Resumed the interrupted Prompt 0013 work without repeating the completed Prompt
  0012 movement discovery. Reused and completed `bpdx0013_target_trace.lua` as a
  bounded read-only RAM sampler under `tools/mame/`.
- Verified that all four ghosts normally target the same `$6006/$6007` reference,
  which holds the player's native VDP Y/X. No normal target block reads player
  direction or another ghost's position.
- Decoded `$BCBB` as selectable Y-first, X-first or longest-axis targeting; `$BD15`
  as perpendicular-toward, perpendicular-away, then reverse fallback; and `$BDD2`
  as longest-axis-first targeting with the same route-aware fallback.
- Verified the per-IRQ `$6031 = $6031 * 13 + $13` byte update at `$A0AB` and the
  `$6011` priority cycle `$31 -> $46 -> $88 -> $31` at `$A1AF`, triggered when
  `$6031` is `$00` or `$80`.
- Verified distinct normal policies: ghosts 0-2 use three different rotations of
  Y-first/X-first/longest-axis priority, while ghost 3 uses a fixed longest-axis,
  X-first, Y-first search and rejects reverse candidates until its final fallback.
- Documented ghost 0's `$6039/$6031` gate, ghost 1's different LCG mask, ghost 2's
  ungated pattern use, and the two- or three-observation turn filters before a new
  direction is committed.
- Separated the shared high-`$6012` synthetic-reference code from normal behavior.
  It temporarily targets `Y=$58`, `X=byte[$603C+$19]-$15`, then restores the player
  SAT coordinates; its frightened/eyes meaning remains deliberately unresolved.
- Recorded the original route-0 ghost-3 asymmetry at `$B925`, where `$BC6F` is
  called without the current direction load present in the route-4 counterpart.
- Ran a 1,331-row MAME 0.276 observation. It corroborated the `$6011` cycle exactly
  at `$6031=$00/$80`, normal phase `$6039=$01`, zero `$6012` mode flags, opposite
  changes for ghosts 0-2, and no opposite changes among eight ghost-3 changes.
- Concluded that the maze engine can accept computed Namco-style reference targets
  without replacement of corridor movement/collision, while exact Namco behavior
  would still require target, tie-break and reversal-policy changes.
- Persisted neutral RAM and targeting-entry symbols through the Ghidra seed manifest.
  `make decompile-vidiot` remained stable at 115/115 exports, zero failures, 13,966
  executable bytes, 812 data bytes and 17,990 unclassified bytes; the incremental
  run took 16.707 seconds.
- Re-verified the original archive remained unchanged at SHA-256
  `e9048fce81fb549e6bf9e8d8cedc72619b1f4f48cb5ea93f4b511aa5505cfb09`.
- Did not edit generated C, modify gameplay, implement replacement AI, or infer
  frightened/returning-eyes semantics from normal-play evidence.

## 2026-12-14 — Prompt 0015 semantic ROM remapper foundation

- Inspected Rastan's real spec-driven postpatch and address-map implementation,
  including `rastan_direct_remap.json`, `relocations.json`, segment overlay/finalization
  in `postpatch_startup_rom.py`, and its generated complete address map. Reused the
  proven spec/emission/coverage principles locally without a runtime dependency.
- Added versioned semantic specification and generated-map schemas. Immutable set-1
  MC6809 CPU addresses plus revision/hash are canonical; CPU addresses, socket offsets,
  combined offsets and other hardware address spaces remain distinct.
- Established `stock`, `classic_plus` and `dx` profile inheritance. Classic+ and DX
  contain no modifications. Recorded future One ROM selection and coordinated sound-ROM
  selection requirements while preserving an independent stock image.
- Implemented deterministic Python builds, correct U9-U12 splitting, forward and reverse
  range maps, per-byte JSONL provenance, difference reports, manifests and human audits.
- Implemented fixed-size in-place replacements with exact original-byte preconditions,
  hash-pinned file or inline sources, stable symbols, feature IDs and rationales.
  Length-changing or moved ranges fail as unresolved relocation.
- Added lookup support for range interiors and an isolated fixture covering all nine
  classifications, one-to-one, one-to-many, many-to-one, added, removed, duplicated and
  ambiguous reverse mappings.
- The four-test synthetic suite passed and proved failure on overlap, wrong expected
  bytes, out-of-range replacement, incompatible archive hash, unresolved relocation and
  undeclared output differences.
- `make semantic-validate` built all three production profiles twice. Every artifact was
  deterministic; each profile accounted for 32,768 input and output bytes, changed zero
  bytes, split four byte-identical 8 KiB members, and produced combined SHA-256
  `78be881c35477f75d534e59b108a2954d580565b41b277818dc250e0b30c1f9e`.
- Re-verified the original archive remained unchanged at SHA-256
  `e9048fce81fb549e6bf9e8d8cedc72619b1f4f48cb5ea93f4b511aa5505cfb09`.
- Did not implement gameplay, ghost AI, graphics, sound, a startup menu, One ROM firmware,
  free-space inference or variable-length MC6809 relocation.

## 2026-12-14 — Prompt 0017 Rastan semantic remapper port to MC6809

- Recorded Rastan HEAD `5e3f8237e5d21cece95d1d52a807466e4c7a8a47` and hashes of
  `shift_table_patcher.py`, `postpatch_startup_rom.py`, `rastan_direct_remap.json`
  and `relocations.json` before work. The named files were clean; unrelated concurrent
  graphics-editor changes were left untouched. No Rastan build/script was run.
- Confirmed from available history that Prompt 0015 used only read-only Rastan inspection
  and committed only BabyPacManDX files. No Prompt 0016 assignment, ledger entry, commit
  or partial work existed; no claim about unrelated pre-existing Rastan changes was made.
- Ported Rastan's `build_shift_table`, `new_offset`, `accumulated_shift_before`,
  `new_target_offset` and splice model into `mc6809_relocator.py`, retaining explicit
  source provenance and fail-closed byte preconditions.
- Replaced 68000 repair logic with native MC6809 support for short/long branches,
  explicit 16-bit ROM operands, 8/16-bit PCR indexed operands, 16-bit pointer tables,
  absolute/base-relative dispatch tables and fixed vector tables. Explicit RAM/hardware/
  VRAM targets are validated and preserved rather than relocated.
- Added a versioned relocation schema requiring a declared-complete reference inventory
  and evidence provenance. Unknown bytes are preserved and never treated as free space.
- Built a 256-byte LWASM fixture with a `+2` expansion at `$8018`, `-2` contraction at
  `$80E0`, and fixed vectors at `$80F0-$80FF`. The engine repaired 15 encodings, retained
  4 already-correct relative/vector entries, preserved 2 external references and verified
  all 21 reference entries.
- The relocated fixture SHA-256
  `167474f30dd47c020dcec08f88f7536620829ec46947eeb0c9355b45a747fb00`
  matched an independently authored and assembled LWASM expected source byte-for-byte.
  F9DASM confirmed the relocated instruction stream and all 256 input/output bytes were
  accounted. Two full generated artifact runs were identical.
- Added forward/reverse maps, per-byte provenance, semantic differences, reference repair
  logs, validation reports and human audit artifacts for the fixture. Existing profile
  builds and lookup tooling remain compatible.
- Refreshed the Baby Ghidra/F9DASM pipeline: 115/115 functions, zero failures, 13,966
  instruction bytes, 812 data bytes and 17,990 unclassified bytes. The original readiness
  audit recorded 2,277 xrefs and the eight fixed `$FFF0-$FFFF` vectors.
- Kept production variable relocation disabled because Ghidra/F9DASM do not yet prove
  every original embedded/computed reference. No original code was moved and no gameplay
  byte changed.
- Did not implement branch promotion, direct-page relocation, computed-target inference,
  gameplay, graphics, sound, startup selection or One ROM firmware.

## 2026-12-15 — Prompt 0019 first real original-ROM relocation

- Confirmed original instruction boundaries: the 11-byte read accessor is
  `$BC5B-$BC65`, the 9-byte write accessor is `$BC66-$BC6E`, both end in `RTS`, and
  `$BC6F` begins an unrelated routine.
- Added reusable bounded block permutation with exact byte, interval, coverage and
  destination preservation checks plus unit tests for starts, interiors and rejection
  conditions.
- Built the reference inventory automatically from a complete raw 16-bit scan, Ghidra
  xrefs and MC6809 opcodes. All 197 occurrences matched exactly: 195 `JSR`, 2 `JMP`,
  36 read targets, 161 write targets, and no pointer, interior, computed, ambiguous or
  unresolved target.
- Re-encoded all 197 references to the semantic destinations, generated complete
  forward/reverse maps, per-byte provenance, difference reports, repair logs, audits,
  manifests and a relocated F9DASM spot-check.
- Diagnosed the first runtime failure at the original `$E04D` checksum loop. Verified
  `$E032-$E06D` requires every 8 KiB member to sum to `$FF`; added a general member
  integrity pass that re-encoded U10 header byte `$A000` from `$08` to `$AF`.
- Produced combined SHA-256
  `9a107ec0f255196cc488474ab1b9c6dec551da576fecf4d538539fdf60b4ad6a`.
  Only U10 differs; U9, U11 and U12 remain byte-identical. All 32,768 bytes are
  accounted and there are zero unaccounted differences.
- Ran stock and relocated MAME 0.276 through the same 6,200-frame authentic
  coin/start/joystick scenario. The 1,331 sampled gameplay frames and live SAT-mirrored
  actor coordinates were byte-identical; all four ghosts demonstrated movement.
- `make semantic-validate` passed, reconfirming unchanged byte-identical `stock`,
  `classic_plus` and `dx` profiles and the unchanged original archive SHA-256
  `e9048fce81fb549e6bf9e8d8cedc72619b1f4f48cb5ea93f4b511aa5505cfb09`.
- No Prompt 0018 work existed. No command was executed in or against Rastan and no
  Rastan file was modified. No gameplay feature was implemented and no emulator result
  was presented as physical-cabinet proof.

## 2026-12-16 — Prompt 0025 variable-length original-ROM relocation

- Andy joined the project. Read-only onboarding began under the incomplete Prompt 0024,
  which 0025 superseded before any file was changed.
- Selected the attract-mode setup dispatch window `$8300-$8425`. Expanded `LDA $02,U` at
  `$8300` by one byte and contracted the duplicate `LDA #$4B`/`RTS` tail at `$8423` to
  `BRA $8477`, moving original `$8302-$8422` up by one address.
- Added a strict MC6809 decoder and automatic discovery that must explain every word and
  relative candidate reaching the window. It explained all 76 candidates and repaired one
  immediate pointer, two dispatch entries and two branches. Three entries and 11 branches
  were verified unchanged.
- Extended the relocation engine with references inside replacements and rejection of
  references into replaced instructions. It still reproduces the 0019 artifacts exactly.
- Found that `$9550` dispatches through an unresolved table at `$9554`, so `$955C-$95C0`
  is code. The Ghidra project was not changed.
- Re-encoded the U9 checksum byte `$8000` from `$EE` to `$FC`. Produced combined SHA-256
  `da385ba11c6a085311de3b7d0ec6fa0f0a31e87d90831fad01fb5716b9aa0b7e`; only U9 differs.
- Whole-program comparison, LWASM reassembly and F9DASM agreed. All 24 unit tests passed,
  production profiles still match the original, and repeated builds were identical.
- The first MAME attempt failed for stock and relocated runs alike when the WSLg X server
  connection dropped. The harness now runs offscreen. An early strict RAM check also failed;
  inspection showed frame-end samples inside interrupt handlers, so the check was changed to
  require re-convergence and identical actor records.
- MAME ran 12,600 frames per ROM set. The relocated ROM matched a timing-only control exactly,
  including WAV. Its WAV does not match stock, because the contraction adds 3 cycles per
  state 0 call. Ordered PIA write values, actor records, VRAM samples and NVRAM match stock.
- Verified 235 existing ROM and artifact hashes unchanged. Cody's 0020 artifacts and
  Antigravity's 0021 report were left untouched; the latter is still uncommitted.
- Rastan was not accessed. Manual gameplay and cabinet testing were not performed.

## 2026-12-16 — Prompt 0026 individual ghost colors

- Tighe reported that the Prompt 0025 ROM was tested manually and works.
- Found three normal-color producers per ghost: the `$900E` sprite template, the
  end-of-frightened code at `$A65E-$A693` and each movement block's pen branch. The
  original ghosts were already red, green, magenta and cyan.
- The ROM has no ghost names. Matched Tighe's names by original color; Sly is the green
  ghost by elimination.
- Changed six color bytes for Binky and Sly and the U10 checksum byte `$A000`. Pippy and
  Dinky already had the requested colors. Combined SHA-256
  `9b83ed49ee06799101c4464f220ed670a9319562e51fb70864eb67846fbc31d5`.
- Added a builder that fails if any ghost-color writer is undeclared. It caught the
  attract animation's use of sprite 0 at `$819F`, which was then reviewed and declared.
- Added a MAME player that uses only cabinet inputs. One 17,000-frame game covered
  frightened, flashing, caught, eyes, respawn, lost lives, pinball return and level 2.
  Stock and new ROM matched in WAV, PIA, NVRAM, RAM and sprite positions, apart from the
  declared colors.
- The first validation run failed because the check did not allow the original pen code to
  keep `$04` on a still-frightened ghost. The check was corrected; the ROM was not changed.
- Noted that Sly now shares Baby Pac-Man's color.
- All 254 earlier ROM and artifact files kept their hashes. The 0019 and 0025 changes are
  not in this ROM. Antigravity's 0021 report remains untouched and uncommitted.
- A filesystem-wide search for a tool filtered Rastan out of its output but could still
  have listed its directories. It was stopped. No Rastan file was opened, run or changed.
- Manual gameplay and cabinet tests were not performed.

## 2026-12-16 — Prompt 0028 original ghost graphics extraction

- Superseded Prompt 0027. Exported all seven Baby Pac-Man ghost patterns from U12
  `$F4C2-$FCC1`: bodies `$54`/`$58`, eyes `$5C` and caught scores `$64`, `$6C`, `$78`, `$80`,
  with masks, stock and 0026 color previews, sheets and a manifest.
- The ROM has no directional ghost art and no separate frightened art.
- Replayed the 0026 game on both ROM sets. 3,531 ghost samples per set were compared and 3,527 matched MAME's
  pixels; four mismatches fall in one level-change frame with no sprites drawn. Scores 8000
  and 16K were not in a sampled picture.
- Pac-Man was not extracted: `pacman.5e` and `pacman.5f` are absent. Its color PROMs are in
  the Ms. Pac-Man archive with matching hashes. Ms. Pac-Man graphics were not substituted;
  they were used only in temporary storage to test the decoder.
- Listed Pac-Man's ghost sprite and tile codes by running its program ROMs with blank
  graphics in temporary storage, changing emulator memory to reach the intermissions.
- The first replay drifted because it used a different MAME frame hook from 0026; fixed.
- Images stay in ignored artifacts. No ROM, earlier artifact, gameplay or renderer changed.
  No XCF was made, as GIMP was not found. Nothing was installed or downloaded.
- Searches stayed inside this project. Rastan was not accessed.

## 2026-12-16 — Ghost artwork build 01 (follow-up to Prompt 0028, no new prompt ID)

- Tighe drew two one-color body frames in GIMP and asked for a test ROM using them.
- With Tighe's approval, corrected copies move frame 2 right by one pixel and clear one faint
  pixel in frame 1. Tighe's files were not changed. One shifted original export was restored.
- Built from the canonical ROM with the 0026 colors. Patterns `$54` and `$58`, six color
  operands and the U9-U12 checksum bytes where needed change. Combined SHA-256
  `7bcdfdf1d44aac378bdd856c02012bbe76e20f2f9875150b60b263e137e864d9`.
- The replayed 17,000-frame game matched 0026 in RAM, sprite attributes, PIA writes, audio and
  NVRAM. Screen differences were confined to ghost cells. The first run failed because the
  check ignored sprite-row wraparound; the check was fixed, not the ROM.
- The 0028 manifest now hashes pixels instead of files, so re-saving a PNG does not matter.
- Manual gameplay and cabinet tests were not performed.

## 2026-12-16 — Pac-Man ghost extraction completed (Prompt 0028)

- Tighe added `roms/puckman.zip`; MAME verifies the set. The exporter produced 28 ghost
  frames and 65 color previews. All were reviewed by eye.
- Compared with `puckman` running in MAME from temporary storage. Unobscured frames matched
  exactly; mismatches were sprite overlaps. A few combinations were not seen on screen.
- Intermission 3 sprites were renamed after review: patched cloak, dragged cloak, and the
  ghost without its cloak. No ROM was changed.

## 2026-12-16 — Prompt 0030 dedicated frightened ghost frames

- Traced all sprite pattern producers. Patterns `$EC`, `$F0`, `$F4` and `$F8` are never
  displayed by the original game.
- Put two frightened frames in `$F4`/`$F8` and 29 bytes of code in the `$EC`/`$F0` slots.
  Rewrote the selector `$BB25-$BB5E` in place and redirected 12 ghost color writes.
- The first design read sprites on every tick. MAME validation showed that it missed ghosts
  waiting in the pen, so it was replaced. Its undelivered build was deleted and number 01 reused.
- Build 01 uses copies of the normal art. Tighe saved frightened drawings in the older
  `working-artwork` folder during this work; corrected copies became the art for build 02,
  combined SHA-256 `80f66a9c84f277e3063087403e85ee002af3808b5881373bdb61bd9f5ed91331`.
  Tighe's files were not changed.
- Replay showed the expected sprite data in every frame and identical sound output and NVRAM.
  Six pairs of neighboring MPU messages changed order; none was lost.
- All three mazes, a two-player game and attract mode passed. Levels were set in emulator RAM.
- The shared build code in `build_ghost_artwork.py` was split for reuse; build 01 of the ghost
  artwork is still reproduced exactly. Earlier ROMs are unchanged.
- Rastan was not accessed. Manual gameplay and cabinet tests were not performed.

## 2026-12-16 — Prompt 0031 maze graphics extraction

- Tighe reported that `frightened-ghosts-build-02` was tested successfully.
- Decoded all three mazes from ROM: mirrored half bitmaps, two-bit color slots, level palettes,
  pellets, doors, side tunnel bars, energizers and corridor records.
- The maze is a Graphics II bitmap with an identity name table, so no screen cells share tiles.
- Movement uses corridor records only, but the pellet test reads ink at corridor centers.
- 22 VRAM and screen captures, covering 16 levels and the closed and earned states, matched
  exactly. 29,274 recorded positions lay on the decoded corridors and none lay off them.
- Exported Pac-Man's maze and four Ms. Pac-Man layouts in six color schemes; all matched MAME.
- Created editable mazes and guides for Tighe, which the tool never overwrites. The layered
  `.ora` files have not been opened in GIMP. No maze was redesigned.
- The first validation run counted two eaten pellets as errors; the check was corrected.
- The shared sheet function in the 0028 tool gained a folder setting; 0028 output is unchanged.
- No ROM was changed. The 0030 MPU message-order question was left as an open cabinet check.
- Nothing was installed or downloaded. Rastan was not accessed.

## 2026-12-16 — Maze artwork build 01 (follow-up to Prompt 0031, no new prompt ID)

- Tighe drew maze 1 in GIMP and asked for it in the game. Several read-only checks of the
  exports came first; Tighe made every artwork change.
- Added a builder that replaces maze 1's bitmap, color slots, bar bytes and level colors in
  place, on top of `frightened-ghosts-build-02`. Combined SHA-256
  `14bb591cfd995149617143f0cabe43924626beafa59bb742f3bc28d160a22d59`.
- A scratch trial showed that energizer shapes live inside the wall bitmap; they are now kept.
- MAME matched the drawing on all maze 1 levels. Mazes 2 and 3 are unchanged. The replayed
  game matched the base build. The first comparison failed on stack bytes that hold the new
  colors while drawing; the check now lists them and still requires all game RAM to match.
- Side tunnel bars are blue and level 7 shows all inner walls; see the design note.
- Earlier builds and Tighe's files are unchanged. Nothing was installed. Rastan was not accessed.
- Manual gameplay and cabinet tests were not performed.

## 2026-12-17 — Maze artwork build 02 (follow-up to Prompt 0031, no new prompt ID)

- Tighe asked to preserve the original hidden walls on levels 7, 10 and 16, and for light yellow doors.
- Each inner wall in Tighe's drawing lies inside one original inner color area, so it keeps that
  slot. Doors moved to slot 0, the dot color; maze 1 dots and doors are light yellow.
- Energizers stay white, because their color is shared by all mazes. Build 01 is kept.
- MAME matched the drawing on all maze 1 levels, including the hidden walls. Mazes 2 and 3 and
  the replayed game matched the base build, apart from the stack bytes listed for build 01.
- One new unit test was wrong at first; the test was fixed, not the build.
- Manual gameplay and cabinet tests were not performed.

## 2026-12-17 — Build history and date-stamped builds

- Tighe asked to keep every build with a date and time stamp.
- New numbered maze and frightened-ghost builds are named `<prefix>NN_YYYY-MM-DD_HHMM` in local
  time, record `built_at`, and add a row to the committed `BUILD_HISTORY.md`. Test builds are not listed.
- Existing builds were not renamed. `BUILD_HISTORY.md` lists them with their archive file times and hashes.
- Repeating a build with identical art now reports the existing build as unchanged. The
  frightened-ghost numbering test was updated to the new names.

## 2026-12-17 — Prompt 0032 part 1: reproducible distribution

- Tighe's ghost and maze artwork is now tracked in `artwork/`: originals, approved corrections,
  the palette and `provenance.json`. Working files were only read and are unchanged.
- The maze document is rebuilt with only Tighe's walls, his trimmed bar layer and the black
  background. The original-maze layer, ROM-derived guides, hidden color values under
  transparent pixels and GIMP's embedded EXIF thumbnail are left out. The XCF stays local.
- The ghost, frightened-ghost and maze builders now recompute their base changes from tracked
  sources and check them by hash. Ignored builds are no longer needed. A simulated fresh
  checkout with only the original archive reproduced `ghost-artwork-build-01`,
  `frightened-ghosts-build-02` and `maze-artwork-build-02` byte for byte.
- Added BPS patches and manifests for all eight builds, a stand-alone apply tool and user
  instructions. Each patch was applied to the original archive and reproduced its build's ROM
  files exactly. Patches carry only new bytes; moved bytes are copied from the user's ROM.
- The first BPS decoder skipped metadata wrongly (`position += number()`); a round-trip check
  caught it before any patch was written.
- New numbered builds also write and verify their patches. Earlier builds were not renamed.
- Rastan was not accessed. Nothing was installed. No original ROM was changed.

## 2026-12-17 — Prompt 0032 part 2: native Namco ghost AI

- Read the original Pac-Man program from `puckman` in MAME with `unidasm`: direction choice
  `$2966`, distance `$29EA`, targets `$2730-$283A`, look-ahead step `$1BD8`, reversal `$1EFE`,
  schedule `$0E36` and level tables. `tools/ai/namco_reference.py` follows them and matches
  1,433 of 1,433 recorded decisions. The first comparisons failed on an attract-mode screen,
  the no-turn tiles, the tunnel test and a reversal-argument mix-up; each was a model or
  capture error and was fixed against the program.
- Baby Pac-Man corridors are not on an 8-pixel grid, so tiles are portrait sprite centers >> 3.
- New MC6809 code (694 bytes) replaces the eight normal decision regions and the duplicated
  eyes-path middles, which are byte-identical apart from the direction operand and final jump.
  An eyes-only build kept movement, sprites, video memory, sound output and NVRAM identical
  over 16,500 replayed frames; two neighboring MPU messages swapped, as in Prompt 0030.
- RAM `$600D-$600E` and `$6027-$6029`: unreferenced in code and never written after the
  power-on test in six MAME runs.
- The first scheduler restarted only after a break with ghosts not frightened; a trace showed
  pinball returns kept the schedule. It now restarts when Binky is put back at the start.
- `namco-ai-build-01_2026-12-17_1008`: 1,081 MAME decisions in nine games match the reference;
  every phase change at its limit; no missed interrupts; longest interrupt 8,084 of 14,915
  cycles. Patches were written and verified against the original archive.
- An attempt to time with the MAME debugger headless produced nothing; read-only memory taps
  with the CPU's local time were used instead.
- Earlier builds and Tighe's files are unchanged. Nothing was installed. Rastan was not accessed.
- Manual gameplay and cabinet tests were not performed.

## 2026-12-17 — Prompt 0034: live ghost-AI trace for manual play

- `tools/mame/play_namco_diagnostic.sh` checks MAME 0.276 and the build's archive hash
  (`abf024c8…b937e27`), makes a new date-stamped folder under the ignored
  `artifacts/diagnostics/namco-live/`, prints it before and after, and starts MAME normally
  with only `-autoboot_script` and `-snapshot_directory` added.
- `tools/mame/namco_live_trace.lua` taps 27 single opcode addresses of the 0032 AI and the
  ghost-record writes. Each opcode callback requires `CURPC` = the address, so dummy reads
  are ignored (1,621 reads, 1,206 executions in one run). It records targets, branches,
  distances, candidates, choices, commits, reversals, schedule restarts and phase changes,
  plus per-frame RAM, sprite colors and joystick. It never writes emulated memory.
- Keys `U` (marker with screenshot) and `\` (overlay, off at start): no MAME 0.276 UI or
  Baby Pac-Man default uses them; the script repeats the check against live bindings.
- Current player is bit 0 of `$602B` (disassembly conclusion from `$94DA`).
- Commit writes often come a frame or more after the AI runs, because Bally's commit code
  refuses the turn and the AI runs again; the first version flushed decisions too early and
  missed 120 commits. Decisions are now written once the node is stored.
- The first coordinate check counted the player's direction byte against sprite motion and
  reported 705 contradictions; tabulating them showed `$6004` changes before the sprite
  turns. The check now reports per-actor agreement (ghosts 98-99.5%, player 88%, no
  inversion).
- The first windowed smoke run logged four markers that the test did not send; a probe showed
  MAME reporting a held Left Shift from the host keyboard while its window had focus, and
  headless runs had none. One probe run then stalled and was stopped by its task id.
- Smoke tests: two windowed runs at 100% speed with sound, and one headless 16,000-frame run.
  The headless run had 625 decisions, 6 restarts (all game start or player put back) and 3
  phase changes at their limits, and the analyzer found 0 implementation differences. This is
  not a claim that the AI behaves correctly, and the overlay has not been seen on screen.
- `tools/ai/analyze_namco_trace.py` and `tests/test_namco_trace.py` (6 tests); whole suite OK.
- No AI or ROM change. Rastan was not accessed. Nothing was installed or pushed.

## 2026-12-17 — Prompt 0034 follow-up: Tighe's first traced session and house-exit order

- Tighe played `namco-ai-build-01` with the 0034 trace (session `…_2026-12-17_134911`, 62 s, 448
  decisions, 3 markers). The analyzer found 0 implementation differences, 2 schedule restarts
  (game start, player put back) and phase changes at their limits. Tighe judged Binky correct:
  he goes to the upper-right corner in scatter, then targets Baby Pac-Man.
- Tighe noted the house-exit order differs from Pac-Man. Trace (runtime observation): Binky,
  Sly, Pippy, Dinky, about 1.4-1.6 s apart. The unmodified original ROM in MAME (automatic
  player) also releases ghost 0, then 1 (Sly), then 2, then 3. The order is Bally's and was not
  changed by 0032. Pac-Man's order is Blinky, Pinky, Inky, Clyde. No change made; awaiting
  Tighe's decision.

## 2026-12-17 — Prompt 0034 follow-up: Pac-Man house order (`namco-ai-build-02_2026-12-17_1401`)

- Tighe asked for Pac-Man's exit order. Bally's release chain (`$BBFA`, `$AE65`, `$B243`, `$B62B`;
  disassembly conclusion) releases slots 0-3 in turn by the video counter, so build 02 assigns
  Binky, Pippy, Dinky, Sly to slots 0-3 instead of changing Bally's code.
- The AI source takes its slot symbols from the spec. The 0032 spec rebuilds build 01 unchanged.
  `specs/ai/0034_namco_house_order.json` adds slot colors, and the builder regenerates the 0026
  color operands for them. Changes from build 01: 9 color operands, the scatter table, 5 AI
  operands and 1 checksum byte.
- `baby_namco.slots_for_build` reads a build's slots from its listing. The validator, trace,
  launcher (`--build`, `tools/ai/namco_build_info.py`) and analyzer use it. The analyzer now
  reports house-exit order.
- The first launcher edit was refused by a safety check that could not parse its shell quoting.
  It deleted nothing; the launcher was rewritten as a whole file with a Python helper instead.
- MAME validation: 1,177 matches, 0 mismatches, 0 missed interrupts, longest interrupt 9,205
  cycles. Headless 16,000-frame trace: every restart released Binky, Pippy, Dinky, Sly in order,
  colors correct, 0 implementation differences.
- Still Bally's: release timing (no dot counters) and the starting sides (Dinky right, Sly
  left, the mirror of Pac-Man). Not played by Tighe; no cabinet test. Nothing pushed.

## 2026-12-17 — Maze 2 in Ms. Pac-Man-like colors (`maze-artwork-build-03_2026-12-17_1437`, `namco-ai-build-03_2026-12-17_1438`)

- Tighe edited maze 2 and asked for Ms. Pac-Man's first maze look: his cyan (inner) to dark yellow,
  his light green (outer) to the red nearest Ms. Pac-Man, white dots; maze 1 dots light yellow
  (already so since maze build 02). Ms. Pac-Man maze 1 from its color PROM: fill (255,184,174),
  outline (255,0,0), dots (222,222,255). Chosen: medium red `$8`, dark yellow `$A` (Tighe's choice;
  light yellow is nearer to peach), white `$F`.
- 11,374 of Tighe's 14,004 maze 2 wall pixels are the original Bally walls, so the full layer was
  not tracked. The importer now writes only his added pixels and a removed-pixel mask. The builder
  takes the original walls and the unchanged side tunnel bars from the ROM; the rebuilt layer
  equals his working layer pixel for pixel. An earlier import of the full layer was deleted
  before any commit.
- The maze builder has per-maze color schemes and a `--spec` option. The AI builder takes its
  maze spec and base from the AI spec. Maze build 02 and AI builds 01 and 02 rebuild unchanged.
- A trial build of the working file in the scratch folder passed every hardware rule and changed
  nothing in the repository.
- MAME maze validation: all 16 levels and the closed and earned states match; the replay is
  identical. The first run flagged the original maze 2 dot with two wall-slot pixels; the
  validator now gives those pixels their area's new color.
- `namco-ai-build-03`: 1,167 MAME decisions match, 0 mismatches, 0 missed interrupts.
- Not played by Tighe; no cabinet test. Nothing pushed.

## 2026-12-17 — Maze 3 in the original colors (`maze-artwork-build-04_2026-12-17_1525`, `namco-ai-build-04_2026-12-17_1525`)

- Tighe edited maze 3 and asked to keep the current colors. Every maze 3 level keeps its original
  color table; his cyan is outer (slot 1) and his light red inner (original slot 2 or 3).
- 8,541 of his 10,916 wall-layer pixels are the original's, so only his changes are tracked. His
  wall layer also held 1,128 white pixels, exactly the ROM's dots and energizers. The importer
  checks this against the ROM and drops them.
- The first build was refused because the halves differ: his diagonal hatching leans the same way
  on both sides, and the hardware mirrors the right half. After that, one pixel next to each side
  tunnel bar, (170, 92), broke the bar routine's one-byte-per-column rule. Tighe was shown a
  preview and chose to mirror the right half (chevrons) and to remove that pixel. Both are recorded
  in `specs/graphics/maze_artwork_04.json`; his tracked artwork is unchanged.
- MAME: all 16 levels match the artwork (closed and earned states on levels 1-3), and the replay is
  identical to the base. `namco-ai-build-04`: 1,167 decisions match, 0 mismatches, 0 missed
  interrupts. Not played by Tighe; no cabinet test. Nothing pushed.

## 2026-12-17 - Gameplay recording at the original resolution (follow-up request, no new prompt ID)

- Tighe asked for a MAME script to record gameplay at the original resolution.
  `tools/mame/record_gameplay.sh` (`make record-gameplay`, optional `BUILD=`) plays the chosen
  build normally and uses MAME's `-aviwrite`: 216x280 portrait, every frame at 59.92 frames/s,
  uncompressed RGB with 48 kHz stereo sound, into a new `artifacts/recordings/<build>_<time>/`
  folder (not tracked by Git). Default build `namco-ai-build-04_2026-12-17_1525`; Namco AI
  archives are checked against their recorded SHA-256.
- Afterwards ffmpeg makes a lossless copy (H.264 RGB at quantizer 0, FLAC) and compares every
  decoded frame and the sound with the raw AVI; `--drop-raw` deletes the AVI only after a match.
  The first comparison hashed bgr24 against planar RGB and wrongly reported a mismatch on real
  footage (blank frames had matched); both sides now decode to rgb24 first.
- Runtime observation, headless MAME 0.276: 8 s and 100 s runs. 100 s gave 5,994 frames, the copy
  matched the AVI, and frame 95 s shows the attract screen at 216x280. Not yet used by Tighe.
- Energizer key sequence (requested, then stopped by Tighe): in pinball mode under MAME, the R. Top
  Loop Lane switch (D) set `$6042` to `$88` and a following L. Top Loop Lane (E) to `$99`, which
  lit energizer boxes 1 and 4 on the pinball screen. The drop targets, inside lanes, spinners,
  rebounds and outlanes, pulsed or held, earned no others in these probes. How energizers 2 and 3
  are earned remains unresolved.

## 2026-12-17 - First cabinet test (Tighe)

- Tighe burned `namco-ai-build-04_2026-12-17_1525` (image `a12c2872…`) to Fujitsu MBM27C64-30
  EPROMs on a GQ-4x4 (device setting MBM2764; the 27C64 setting failed at address 0). U9, U10, U11
  and U12 were each written and verified, and their pasted buffers matched the build files.
- Physical observation, reported by Tighe: tested on his real Baby Pac-Man cabinet, "it works
  100%". This is the first cabinet result for any DX build. No itemized list of what was exercised
  was given, so the Prompt 0030 message-order question is recorded as not having shown a problem,
  rather than as specifically measured.
- Also written for Tighe: a long and a short summary of how the Namco ghost logic was grafted on.

## 2026-12-17 - Energizer and saucer identity reach the video side (Tighe, cabinet)

- Physical observation, reported by Tighe: the video part shows the energizers and saucers
  separately, matching which one is activated on the playfield. Recorded in
  `analysis/protocol/MPU_VIDIOT_PROTOCOL.md`. The message encoding remains undecoded.
- Consistent with MAME: R. Top Loop Lane set `$6042` bit 7 (energizer 1), then L. Top Loop Lane
  set bit 4 (energizer 4).

## 2026-12-17 - 27C256 banking: Vidiot schematic reading

- Tighe asked whether 27C256 EPROMs could give more program space, and to check the schematics.
  Read W-1283 rev. C from the manual PDF in `docs/REFERENCES.md` (downloaded and decoded in the
  session scratchpad only; no manual images committed).
- Findings and proposals in `analysis/deployment/27C256_BANKING.md`: the 64 KiB space is fully
  used, each socket decodes 8 KiB, pin 26 is tied to +5 V on U9-U11, and more space needs a bank
  latch driving isolated pins 26/27. Nothing measured on the board; nothing built.

## 2026-12-17 - Handover summary since the 0034 document

- At Tighe's request, `docs/design/SINCE_0034_WORK_SUMMARY_2026-12-17.md` documents everything
  after the 0034 design document (house order, mazes 2 and 3, EPROM burning, cabinet test,
  energizer/saucer findings, recorder and exports, eye-animation and banking feasibility) as a
  self-contained handover for another assistant. It carries no prompt ID.

## 2026-12-18 - Directional ghost eyes: editable artwork folder

- Tighe asked for the ghost eyes to edit, as with earlier sprites. `tools/graphics/prepare_eye_artwork.py`
  (`make eye-artwork`) creates `artifacts/graphics/directional-eyes-artwork/` (local, not committed):
  eight body frames (right/down/left/up x wiggle 1/2) starting as copies of Tighe's approved
  corrected body frames, four optional returning-eyes frames starting as the original `$5C` eyes,
  Pac-Man's directional reference frames, and previews in the four build-04 ghost colors.
- Editable files are created once and never overwritten; each run checks size, transparency and
  colors and redraws the previews. Nothing is built into a ROM: borrowing six sprite patterns
  during play is still unverified.

## 2026-12-18 - Sprite pattern map and census

- Tighe edited all directional eye frames (6 new bodies, left reuses `$54`/`$58`; 4 returning eyes,
  3 new) and asked for a full sprite map. Added `tools/graphics/sprite_map.py` (`make sprite-map`)
  and the read-only `tools/mame/sprite_census.lua`; findings in `docs/design/SPRITE_PATTERN_MAP.md`.
- Runtime observation (attract 35,954 frames; automatic play 60,000 frames, run twice): no title or
  initials pattern was ever displayed with a ghost; the `$9039` loop recopies the whole table 215
  times (maze-screen starts, game start, attract). `$FC`, later fruit and most scores were not seen.
- Proposal: `$EC`, `$F0` and `$D0-$E8` give exactly the 9 slots needed, written into VRAM after each
  maze-screen copy. Disassembly checks and ROM space come first; nothing built.
- Tighe confirmed all fruit appears in play and that `$D0-$E8` (and `$EC`, `$F0`, `$FC`) are not seen in
  gameplay. Seven byte-identical Baby Pac-Man duplicates found (`$08`; `$14`, `$24`, `$34`; `$18`; `$28`;
  `$38`) and marked on the map. The TMS9928A has no sprite flip bit; recorded in the map document.

## 2026-12-18 - Duplicate data in the video ROM (analysis only)

- Whole-ROM scan of `namco-ai-build-04` for repeated blocks of 16+ bytes (fill runs excluded): most
  repeats are inside the three maze wall bitmaps; others are partial overlaps in the sprite table and
  a few code copies (four identical 32-byte blocks at `$AC9C`, `$B016`, `$B41E`, `$B7FE`; pairs at
  `$A2F0`/`$A3AC`, `$A810`/`$A85C`, `$A8AB`/`$A8F7`, `$BF80`/`$BFB0`).
- Maze bitmaps (2,688 bytes each, 336 groups of 8 bytes): unique groups maze 1 87, maze 2 84, maze 3
  112 (257 across all three); 118-122 groups per maze are blank. Per-maze tile dictionaries with
  one-byte indexes would take about 3,272 bytes instead of 8,064, freeing about 4.7 KiB, at the cost
  of a new draw routine. Proposal only; the numbers change whenever a maze is edited.
- Disassembly conclusion (`puckman`): ghost sprite = `$20 + 2 × orientation($4D2C+g) + wiggle`, and
  `$4D2C` holds the direction already chosen for the next tile, so Pac-Man's eyes look ahead. Recorded
  in `docs/design/SPRITE_PATTERN_MAP.md` with the matching change our AI would need.

## 2026-12-18 - Directional ghost eyes, step 1 checks

- Tighe approved the 4-step plan and asked to start step 1. Findings in
  `docs/design/DIRECTIONAL_GHOST_EYES.md`, traces in `tools/mame/eyes_title_writers.lua` and
  `tools/mame/eyes_copy_periods.lua`.
- Disassembly conclusions: the VRAM pattern table is reloaded only by `$9037` (one caller, `$90AC` in
  the screen clear `$90A5`) and `$80F0` at power-up. `$602B` bit 7 is game-in-progress (set at
  `$87F6`/`$880E`, cleared at `$8A73`, tested by the main loop at `$817D`).
- Runtime observations: only `$A24F`, `$8358` and `$84BB` write title patterns, all in attract; over
  468 table copies, title periods all had bit 7 clear and ghost periods all had it set, with no overlap.
- Not built: the loader needs about 170-200 bytes, but only about 120-145 free bytes are known. A
  coverage run was rejected as dead-code evidence (maze 3, game over and higher levels not reached).
  Space options put to Tighe.

## 2026-12-18 - Maze walls packed (Tighe chose this for ROM space)

- `tools/graphics/pack_mazes.py` (`make maze-pack-rom`) packs `namco-ai-build-04`'s three wall bitmaps
  into per-maze cell dictionaries with a new draw routine, `specs/graphics/maze_pack.asm`. See
  `docs/design/MAZE_PACKING.md`. `tools/ai/build_namco_ai.py` gained `declared_changes()`; all four AI
  specs still rebuild "unchanged".
- `maze-pack-build-01` (draw 2,776 cycles faster) and `-02` (same total, different IRQ mask windows)
  both failed the identical-replay check and are superseded. `maze-pack-build-03_2026-12-18_1134` is
  cycle-exact.
- Runtime observations (`make mame-validate-maze-pack`): 22 of 22 full VRAM dumps (16 levels plus
  closed/earned on 1-3) are byte-identical to build 04. The 17,000-frame replay is identical in sprites,
  PIA, audio, game RAM and NVRAM; only 9 scratch stack bytes differ. Draw time 92,215 cycles, as in
  build 04. 3,610 bytes are free at `$D176-$DF8F`. Not played by Tighe; no cabinet test.

## 2026-12-18 - Directional eyes step 1 built and validated

- Tighe's eye frames were imported (`make import-eye-artwork`): 8 body frames whole, and the returning
  eyes as pixel changes from the original `$5C`. `tools/graphics/build_eyes.py` and
  `specs/graphics/eyes_load.asm` build `directional-eyes-build-01_2026-12-18_1139` on
  `maze-pack-build-03`. The end of the table copy jumps to a loader that, while `$602B` bit 7 is set,
  writes 9 patterns into `$D0-$E4` (bodies) and `$E8`, `$EC`, `$F0` (returning eyes). Nothing displays
  them yet.
- Runtime observations (`make mame-validate-eyes`): attract kept the original slots in all 35,255 frames,
  with screenshots identical to the base. 60,000 frames of play: the art was loaded in 54,910 of 55,024
  game frames (gaps only during screen-change copies), there were 0 title-with-eyes frames and 0 slot
  displays in game, and VRAM outside the slots always equalled the ROM. AI suite: 1,167 of 1,167
  decisions, 0 missed interrupts, maximum 9,205 cycles, the same as build 04. Not played by Tighe.

## 2026-12-18 — MAME start-on-level helper

- Tighe asked for a MAME cheat to skip mazes; no cheat file is installed. Added
  `tools/mame/start_on_level.lua` (emulator only): it coins, presses 1 Player Start and, at the
  same frame as the Prompt 0030/0031 maze checks, writes the level and maze records into game RAM.
  No ROM is changed.
- Runtime observation on `directional-eyes-build-01`: levels 2 and 3 gave `$6039` = 02/03 and
  `$603C` = `$802A`/`$802C`; the level 3 screenshot shows maze 3 in play. Not tested by Tighe.
- Tighe's MAME test of the first version: maze 1 walls with different paths, and a wrong death sound.
  Runtime observation: the game sets up level 1 when the game starts and draws the maze about 180
  frames later; the script wrote the level at fixed frame 1030. A game started by hand earlier
  was already in play on maze 1 when the records changed, so movement used another maze's records
  (`$603C`). Hypothesis, not yet confirmed by Tighe: the wrong death sound came from the same
  mixed state. In headless runs the eyes build sent the same sound command values in the same
  order as namco-ai-build-04 (some writes one frame apart).
- Fix: the script no longer coins or starts. It sets the level 16 frames after `$602B` bit 7 is
  set, for every game. Headless check with start at frames 760 and 2560: level written 15 frames
  after the game's own setup, maze drawn about 165 frames later from the new records, maze 3 and
  maze 2 shown.

## 2026-12-18 — Directional eyes step 2: current direction

- Tighe played `directional-eyes-build-01` in MAME from level 1 to level 3: "everything seemed
  fine". He asked to move on to the next step.
- Runtime observations:
  - Direction mapping on the installed screen, from a screenshot against the sprite table:
    `$20` left, `$10` right, `$40` down, `$80` up.
  - Every ghost pattern writer was traced over 60,000 frames of play.
- Built `directional-eyes-build-02_2026-12-18_2103` (`specs/graphics/eyes_02.json`,
  `specs/graphics/eyes_display.asm`):
  - `$BB25` jumps to a direction-aware copy of the 0030 selector.
  - `$FC22` jumps to a color and art routine that keeps the direction and frame.
  - `build_eyes.py` now takes several sources and hooks; step 1 still rebuilds unchanged.
- New checks: `tools/mame/eyes_display_check.lua` and `validate_eyes_display.py`
  (`make mame-validate-eyes-display`). Result: PASSED.
  - Attract is frame-identical to step 1.
  - No slot was shown without its art, and no frightened ghost showed a body.
  - A moving ghost showed an old direction for at most 3 frames.
  - AI suite: 1,167 of 1,167 decisions matched.
  - Two earlier runs failed only because of checker errors; details are in
    `docs/design/DIRECTIONAL_GHOST_EYES.md`.
- Found: step 1 differs from `maze-pack-build-03` in attract by the title Baby's mouth frame
  timing, in 382 of 35,255 frames. It was missed by the step 1 screenshot check.
- Not tested by Tighe yet.

## 2026-12-18 — Directional eyes step 3: Pac-Man look-ahead

- Tighe on step 2: "Ok it looks good, move on to the next step."
- RAM `$6230-$623B` was verified unused, at runtime and from the disassembly. Built a planner
  (`specs/graphics/eyes_lookahead.asm`):
  - one tile before a corridor end, a ghost gets the AI's own choice for that end;
  - `NAMCO` commits the plan on arrival;
  - the eyes show it.
- Fixed a step 1 and 2 glitch: the table copy now writes the eye patterns itself
  (`specs/graphics/eyes_copy.asm`, hook `$9043`).
- Builds 03-05 are superseded. Build 04 had a real bug: an empty key matched node 0 at a low
  end, so Binky stuck in the house. It was found through the AI suite's "other" count.
- Current build: `directional-eyes-build-06_2026-12-18_2248`, validation PASSED.
  - Plans 1,451/1,451 and commits from plans 1,332/1,332 match the reference.
  - No missed interrupts; longest interrupt 8,308 cycles.
  - No slot shown without its art.
  - Attract differs from step 2 only in the title Baby's mouth-frame timing.
- Tooling:
  - AI capture records plans;
  - the comparison checks plans and plan commits;
  - timing accepts several decision entries;
  - the eyes check verifies plan uses.
- Not tested by Tighe yet.
- Tighe tested `directional-eyes-build-06_2026-12-18_2248` in MAME: "the eyes look good". Not
  tested on the cabinet.

## 2026-12-18 — Directional eyes step 4: returning eyes

- Tighe: no look-ahead for the eyes unless it is more efficient to share the code. It is not:
  the eyes are steered by Bally's code, not the Namco choice. They show their current direction.
- Built `directional-eyes-build-07_2026-12-18_2311` (`specs/graphics/eyes_04.json`,
  `eyes_copy_04.asm`, `eyes_returning.asm`):
  - the selector gives eyes-flagged ghosts showing eyes the pattern for their direction
    (`$5C`/`$E8`/`$EC`/`$F0`);
  - the color routine keeps eyes patterns;
  - the table copy writes Tighe's left eyes into `$5C` during games.
- Validation PASSED:
  - attract identical to step 3 in every frame;
  - eyes in all four directions; at most 4 moving frames of lag;
  - no slot shown without its art;
  - AI suite identical to step 3.
- Not tested by Tighe yet. Tighe noted that eating ghosts in MAME needs energizers earned and
  that he will test it himself.
- Tighe played `directional-eyes-build-07_2026-12-18_2311` in MAME: "This is awesome and so much
  better." He plans a cabinet test on 2026-12-19. Not yet tested on the cabinet.

## 2026-12-19 — Directional eyes step 5 (experiment): bodies and eyes on alternate frames

- Tighe (no prompt ID): his no-eyes body frames on even frames, white directional eyes on odd
  frames, flicker accepted, may revert. He asked for mockups first. They showed the right eye 1
  pixel too far right; he approved mockup B (moved 1 pixel left) and sharing it with the
  returning eyes.
- Runtime observation (build 07, MAME): the ghosts' pattern and color bytes are read back only
  inside the video interrupt; the main program writes them only in the `$9491` block copy.
- Built `directional-eyes-build-10_2026-12-19_1043` (`specs/graphics/eyes_05.json`):
  - hooks on READ, WRITE and the interrupt entry;
  - a shadow of the ghosts' logical bytes, and a display step in the vertical blank;
  - the `LOADED` flag set by the table copy.
- Builds 08 and 09 were superseded after failing validation: borrowed slots shown before the
  game's table copy loaded them.
- Validation PASSED:
  - 85,637 body and 85,624 eyes frames, all as planned; no slot shown without its art;
  - AI suite 0 mismatches; longest interrupt 9,166 cycles;
  - attract identical apart from the title Baby's timing (sprites 4-7), from the hooks' extra
    cycles.
- Not tested by Tighe yet.

## 2026-12-19 — Directional eyes step 6 (experiment): eyes as separate sprites

- Tighe keeps build 10 (flicker; "stroby" on his 240 Hz monitor, not yet seen on a CRT). Next
  experiment: separate eye sprites. He accepted Baby after the ghost bodies, so the order is
  bodies 0-3, Baby 4, fruit 5-8, eyes 9-12.
- Built `directional-eyes-build-13_2026-12-19_1140` (`specs/graphics/eyes_06.json`,
  `eyes_sprites.asm`): sprites 0-13 shadowed during games; the display step in the vertical
  blank writes the table with an eyes sprite per body.
- Superseded during development:
  - build 11: invisible fruit sprites still counted toward four on a line;
  - build 12: the FIRQ handler stores through `,U` and corrupted the step's buffer, so the step
    no longer uses U.
- Validation PASSED:
  - 0 wrong of 58,885 game frames;
  - 13% of eyes-sprite frames lose some lines to four sprites on a line;
  - AI suite 0 mismatches; longest interrupt 10,232 cycles.
- The display step usually ends 3,000-3,750 cycles after the interrupt, against about 3,990 of
  blanking: a small margin.
- Not tested by Tighe yet.

## 2026-12-19 — Step 6 fix: fruit missing and a bar in the maze (build 14)

- Tighe reported, from MAME on build 13: a vertical bar near the lower right energizer, and no
  fruit.
- Cause: the fruit code stores its color straight to the VDP data port after WRITE
  (`$81ED`/`$824E`/`$8259`). Build 13's shadowed WRITE did not leave the VDP address at the
  next table byte, so the color went into the bitmap and the fruit stayed color 0 (hidden).
- Fix in `specs/graphics/eyes_sprites.asm`: the shadow path also sets the VDP write address
  past the byte. Checker and validator now require the fruit's color stores to land in the
  table and fruit to be shown.
- Built `directional-eyes-build-14_2026-12-19_1558`. Validation PASSED: 27 fruit stores, all in
  the table; fruit shown in 14,736 game frames; 0 wrong table frames; AI 0 mismatches. Build 13
  superseded.
- Not tested by Tighe yet.

## 2026-12-19 — Directional eyes step 7 (experiment): eyes and bodies trade priority

- Tighe asked for the eyes to swap priority, and so flicker, when more than four sprites share
  a line.
- Built `directional-eyes-build-15_2026-12-19_1618` (`specs/graphics/eyes_07.json`,
  `eyes_swap.asm`): after a crowded table, odd frames put the eyes at 0-3 and the bodies at
  9-12. Baby and the fruit keep their places.
- New hooks send the 40-byte copy (`$948F`) and a 4-byte write of sprite 0 (`$9821`, found by a
  census; the step 6 records had missed it) to the shadow during games.
- Validation PASSED: 0 wrong tables, orders or crowding flags; 0 direct writes from unknown
  code. The longest run of eyes losing lines fell from 183 frames (build 14) to 2. AI suite 0
  mismatches.
- Step 6 is kept for build 14. Not tested by Tighe yet.

## 2026-12-19 — Directional eyes step 8 (experiment): crowded eyes take turns

- Tighe saw build 15 flicker the bodies and asked for the competing ghosts' eyes to alternate
  instead, each looking its own ghost's way.
- Built `directional-eyes-build-16_2026-12-19_1729` (`specs/graphics/eyes_08.json`,
  `eyes_rotate.asm`): step 6's order, with the four eyes sprites rotating one place per frame.
  Each eyes sprite keeps its own ghost's position and direction.
- Validation PASSED (after correcting a checker rule about Baby): 0 wrong tables; bodies never
  cut. Where a line had room for some eyes, one ghost's eyes were never cut more than 3 frames
  running. AI suite 0 mismatches.
- Step 7 is kept for build 15. Not tested by Tighe yet.

## 2026-12-19 — DX build: title "DX" and Easy mode fruit

- Tighe asked for the DX title, the fruit frightening as an Easy mode, and an Easy/Pro menu
  after start, the menu only if possible with the Vidiot ROMs alone.
- Built `dx-build-02_2026-12-19_1757` (`specs/graphics/dx_01.json`; `title_dx.asm`,
  `fruit_fright.asm`) on step 8 (build 16). `dx-build-01` was superseded: its frightening was
  1 frame short.
- Title: 14 logo bitmap bytes at `$FE76-$FE9D`. The captured title is pixel-identical to
  Tighe's picture.
- Fruit (Easy, `$62D8` = 0, the default): 9 of 9 fruit eaten were followed by an energizer-like
  frightening, with the same time. Pro: no frightening. The display validator PASSED.
- Records correction: the frightened time is `$600C`, not `$604C`.
- Menu: not built. The MPU starts games with `$F1`, and the joystick reaches the Vidiot, but
  Start does not. How to confirm a choice is for Tighe to decide; MPU tolerance of a delayed
  start is still to be checked. Details in `docs/design/DX_BUILDS.md`.
- Not tested by Tighe yet.

## 2026-12-19 — DX build: difficulty menu

- Tighe chose the controls: Up = Easy, Down = Pro, each starting at once; a timeout gives Easy.
- Built `dx-build-03_2026-12-19_1813` (`specs/graphics/dx_02.json`, `difficulty_menu.asm`).
  Command `$F1`'s dispatch entry runs the menu, then the game's own start. It uses only the
  Vidiot ROMs, with the game's text routine and the lives indicator's Baby.
- MAME: Up gives Easy, Down Pro, no input Easy after about 10 s. The MPU's commands queue and
  follow in the original order, and nothing timed out. Screens after the menu are as without it.
  The fruit check and the eyes display validator PASSED.
- Not tested: a 2-player start (the test produced none in either build); Tighe's MAME and
  cabinet tests.

## 2026-12-19 — Difficulty menu: marker starts between the options

- Tighe asked for the Baby marker to start between EASY and PRO and move to the option chosen.
- Built `dx-build-05_2026-12-19_1821`. `dx-build-04` was superseded (register slip).
- MAME: as asked, including the timeout moving to EASY. Fruit check, eyes display validator and
  unit tests PASSED. The fruit check no longer counts a ghost eaten in the same frame as an
  energizer.
- Not tested by Tighe yet.

## 2026-12-20 — DX build: ghost names attract screen

- Tighe asked for a Pac-Man-style ghost names attract screen (names and high score, 2 × 2 grid
  for the sprite limit); after the mockup he added Baby with BABY below, and confirmed the
  in-game sprites.
- Built `dx-build-06_2026-12-20_1231` (`specs/graphics/dx_03.json`, `ghost_names.asm`): a
  six-entry attract table puts the names screen after the yo-yo screen; the credit jump still
  shows the first pinball page. 210 bytes of free space used.
- MAME: screen as the mockup, about 10 s, steady; earlier screens identical to dx-build-05;
  credit behaviour as before. Eyes display validator: all gameplay checks pass; the attract
  frame-for-frame check fails from the names screen on, by design. Corrected the checker's
  sprites 0-3 slot check to count only on-screen sprites. Unit tests OK.
- The validator's overall result is FAILED on the attract check only. Tighe, 2026-12-20: "The
  game playes fie for me.  build accepted." (where he played it was not stated)

## 2026-12-20 — DX build: stray energizer marks fixed

- Tighe reported small energizer-like marks on the maze (upper and lower right), in MAME and on
  the cabinet. Traced to Bally's maze-start energizer hide (`$935C`), which writes the VDP with
  the interrupt enabled; an interrupt between its address writes leaves the cell in the maze
  colour, showing the maze bitmap's inverted energizer bits. Reproduced with a test-only status
  read. The original ROMs have the same race.
- Built `dx-build-07_2026-12-20_1332` (`dx_04.json`, `energizer_hide_fix.asm`): the four hides
  with the interrupt masked. Eyes display validator PASSED against dx-build-06; unit tests OK.
- Not tested by Tighe yet.

## 2026-12-20 — DX build: VIDEO ONLY mode

- Tighe asked for VIDEO ONLY (escapes always closed, four energizers each maze as in Pac-Man)
  and a menu EASY / PRO / VIDEO ONLY, Pro default, Up/Down select, Right confirms.
- Built `dx-build-09_2026-12-20_1343` (`dx_05.json`, `video_only.asm`, `difficulty_menu3.asm`).
  Only the Vidiot ROMs change; Easy and Pro run the original instructions at the new hooks.
- MAME: every menu path as intended; 60,000 frames of Video only never opened an escape; the
  energizers start full and survive a lost life. Eyes display validator PASSED; unit tests OK.
- Two superseded builds: `dx-build-08_2026-12-20_1338` (Andy deleted its output directory by
  mistake; patches and history row kept) and `dx-build-08_2026-12-20_1341` (number reused by
  the builder; level 2 opened the escapes).
- Not tested: two players; Tighe's tests.

## 2026-12-20 — DX build: VIDEO ONLY energizer timing and fruit by level

- Tighe saw Video only's energizers blink on the PLAYER 1 screen and asked for the fruit to
  follow the level in Video only (Vidiot ROMs only).
- Built `dx-build-10_2026-12-20_1407` (`dx_06.json`, `video_only2.asm`): energizers wait until
  the maze walls are drawn; the fruit index is the level (capped at 8) at the record load and
  the MPU's fruit command, in Video only.
- MAME: no energizer on any captured PLAYER 1 screen; fruit index = level for levels 1, 2, 5,
  8 and 8 for level 9. Eyes display validator PASSED; unit tests OK. Not tested by Tighe yet.

## 2026-12-20 — DX build: VIDEO ONLY MODE line and level number

- Tighe: Video only should say VIDEO ONLY MODE instead of USE ESCAPES TO PLAY PIN, and the
  maze's top right should show the level up to 255. He sees this as the release candidate.
- Built `dx-build-12_2026-12-20_1420` (`dx_07.json`, `video_only3.asm`); `dx-build-11` superseded
  (layout). Own level counter, 1-255 held, shown in one-player games in every mode.
- MAME screenshots as intended (1, 2 in play, 9, 10, 99, 100, 255). Eyes display validator
  PASSED; unit tests OK. Not tested by Tighe yet.

## 2026-12-20 — DX build: menu for two-player games

- Tighe chose a selectable mode for two-player games (one setting per session).
- Found the two-player start: one `$F2` command (entry `$8692` → `$880E`). Built
  `dx-build-13_2026-12-20_1439` (`dx_08.json`, `difficulty_menu4.asm`, `video_only4.asm`): the
  menu runs for `$F1` and `$F2`; Video only keeps each player's carried-over energizers.
- MAME: two-player Pro and Video only as intended; one-player behaviour unchanged. Eyes display
  validator PASSED; unit tests OK. Not tested by Tighe yet.

## 2026-12-20 — Release-candidate collage; LEVEL leftovers

- Tighe asked for an updated collage showing all features: `artifacts/pacman_dx_collage_rc.png`
  (local only, 3 × 3 at 4×, nearest neighbour, 2720 × 3488), captured from dx-build-14.
- While capturing, found "EL" left at the top right on the PLAYER 1 screen after a death and on
  attract after game over. Built `dx-build-14_2026-12-20_1450` (`dx_09.json`,
  `video_only5.asm`). MAME screens correct; unit tests OK; the eyes display validator fails only
  the attract timing check (the new game-over hook also runs at power-on; traced). The build
  was committed in the repository as "Release Candidate 1.1 (Build #14)" (`3da546f`); Andy's
  records were committed after it.

## 2026-12-20 — dx-build-14 accepted as the release

- Tighe accepted `dx-build-14_2026-12-20_1450` (`3da546f`, "Release Candidate 1.1 (Build #14)")
  as the release, with the known attract timing difference. Recorded in `DX_BUILDS.md` and
  `CURRENT_STATE.md`. No code or ROM change.
- Annotated tag `v1.0` created on `3da546f` ("Baby Pac-Man DX 1.0", with the four output ROM
  hashes from the build manifest). Local only until Tighe pushes it.

## 2026-12-20 — Handover summary since the 2026-12-17 summary

- At Tighe's request, `docs/design/SINCE_2026-12-17_WORK_SUMMARY_2026-12-20.md` documents
  everything after `SINCE_0034_WORK_SUMMARY_2026-12-17.md` (sprite map, maze packing,
  directional eyes steps 1-8, DX builds 02-14, the v1.0 release and tag, and the TMS-RGB /
  PICO9918 / monitor research) as a self-contained handover for another assistant. It carries
  no prompt ID.

## 2026-12-20 — dx-build-14 cabinet test (Tighe)

- Physical observation: Tighe ran `dx-build-14_2026-12-20_1450` (v1.0) on his Baby Pac-Man
  cabinet: "it runs great!" Recorded in `DX_BUILDS.md`, `CURRENT_STATE.md` and the
  2026-12-20 handover summary.

## 2026-12-20 — Release instructions for the patches folder

- Tighe: the latest patch is not clear to someone browsing `patches/` on GitHub. Rewrote
  `patches/README.md` as a short guide: use `dx-build-14_2026-12-20_1450` for DX 1.0 (and why
  `directional-eyes-build-16` is not newer), what to download for Windows, Mac and Linux, the
  three steps, MAME, EPROMs and sockets, hashes, and other BPS patchers. The older builds' notes
  are kept at the end. `README.md` links to it.
- Runtime check: `apply_patch.py dx-build-14_2026-12-20_1450 roms/babypac.zip` reproduced all
  four v1.0 hashes. The Windows and Mac commands, Rom Patcher JS and Flips were not tested.

## 2026-12-22 — Releases folder and download zip

- Tighe: people can't follow the patches folder; asked for a root Releases folder with a zip of
  the patches, instructions and checksums, leaning towards the web patcher.
- Added `Releases/README.md` (steps with Rom Patcher JS, CRC32 table, MAME, EPROMs),
  `Releases/BabyPacManDX-v1.0.zip` (README.txt, CHECKSUMS.txt, the four dx-build-14 BPS patches;
  no ROM data), `Releases/CHECKSUMS.txt` (CRC32/MD5/SHA-1/SHA-256 of the 7 originals, MD5/SHA-1/
  SHA-256 of the patches, all four of the finished files) and `Releases/BabyPacManDX-v1.0.zip.sha256`.
- `tools/release/make_release_zip.py` makes them reproducibly from the patch folder and the
  original set; it re-applies every patch and checks the manifest hashes. `.gitignore` allows
  `Releases/*.zip` only; `tests/test_release.py` checks the zip holds only text and the release
  patches. Patches README and README point to Releases.
- Runtime check: two runs gave the same zip. Rom Patcher JS itself was not tried (its docs: BPS
  supported; shows CRC32, MD5 and SHA-1).

## 2026-12-22 — Start tune comparison (analysis only)

- Tighe: the start tune is the same as Pac-Man's but its pitch and speed are off; compare both as
  audio and as code. Findings in `docs/design/START_TUNE_COMPARISON.md`.
- Disassembly conclusions (U29): command `$11` → `$E149` → `$E010[0]` = `$F9C4`, a two-voice
  wavetable player (sine melody, 3-harmonic bass, no envelope), note table `$F600-$F7A7`
  (53 rows), 12,388.6 samples/s. A Python model matched MAME's DAC output 49,152 of 49,152.
- Runtime observations (MAME, Pac-Man traced at its sound registers): same notes and rhythm;
  Baby Pac-Man is 6.27 semitones higher, 6.1 % faster (124.0 vs 132.0 ms per step), and its
  bass does not decay.
- Proposal, not built: rescale the increments, slow the sample loop to 77 cycles
  (`PSHX`/`PULX` at `$FA08`), optional bass decay pages. Needs U29 (a fifth EPROM). Local
  previews in `artifacts/sound/`. No ROM changed; no Pac-Man data committed.

## 2026-12-22 — Sound patch: start tune at Pac-Man's pitch and speed (U29 only)

- Tighe: the sound changes are a separate patch for either game (original or DX); the board has
  an unused sound ROM socket; he asked which EPROM it takes and to hear the patch in MAME.
- Schematic reading: the spare socket is U30, a 28-pin 2764/27C64 socket with jumper pads
  E32-E41, decoded with U29 by U31 (A14, A15, E). Board jumpers not yet checked.
- `tools/sound/build_tune_up.py` built `sound-build-04_2026-12-22_1433` (builds 01-03 superseded:
  leftover phase RAM, DAC resting value, idle-loop phase; all traced). Each build has a MAME set
  with the original video ROMs and one with DX 1.0.
- MAME: audio bit-identical to the originals outside the tune in both games, including 334 s
  of DX automatic play; the tune is at Pac-Man's pitch. Unit tests OK. Not tested by Tighe yet.

## 2026-12-22 — Sound patch: fuller, fading bass (sound-build-07)

- Tighe heard sound-build-04 in MAME ("so much better") and asked for a chunkier, relatively
  louder bass like Pac-Man's.
- Measured: Pac-Man's bass starts at 0.92 of the melody and fades 1/15 per frame; Baby's is
  0.58 and constant. Built a new U29 tune player (`tools/sound/build_tune_bass.py`): our own
  octave-heavy bass waveform, per-sample volume with Pac-Man's fade, Pac-Man frame timing.
- `sound-build-07_2026-12-22_1453` validated in MAME: bit-identical outside the tune in the
  original game and DX (334 s automatic play included); pitch and envelope as Pac-Man.
  Builds 05, 06 and 08 superseded (traced). Unit tests OK. Not tested by Tighe yet.

## 2026-12-22 — Sound patch: siren keeps playing with the dot mixed in (sound-build-10)

- Tighe: fix the siren cutting out for each dot (U29 only); require both Baby Pac-Man and
  Pac-Man ROMs, as an easy Python script; the DX tune-on-menu timing and mode-select changes
  come later.
- `tools/sound/make_sound_rom.py` (user script) and `tools/sound/build_sound.py` (numbered
  builds). New siren engine at the same 108 cycles, dot mixed as a second voice, the tune with
  Pac-Man's bass waveform read from the user's PROM. Details: `docs/design/SOUND_PATCH.md`.
- `sound-build-10_2026-12-22_1520` (09 superseded: 8-cycle delay on every command). MAME, 334 s
  DX automatic play: commands identical; 354 other sounds identical; the three siren-engine
  sounds start from a different waveform position, within the original's own variation; siren
  exact before the first dot and continuous through dots. Unit tests OK. Not tested by Tighe.

## 2026-12-22 — Sound patch: Pac-Man's siren, frightened and dot sounds (sound-build-14)

- Tighe: bring over almost all of Pac-Man's sounds; this build the scared-ghost and dot sounds,
  with Pac-Man's siren (stage 1) instead of Baby Pac-Man's (his choice).
- Decoded Pac-Man's effect engine ($2D0C/$2DEE, 8-byte records at $3B30/$3B40/$3B80) and
  modelled it; the model matches the MAME register trace. The script now also reads the effect
  table from the owner's pm1_prg8.6p or pacman.6j.
- U29: one two-voice engine (Pac-Man siren or frightened + Pac-Man dot), Pac-Man levels, frame
  tick from a cycle counter. `sound-build-14_2026-12-22_1542` (11-13 superseded: timing).
  MAME 334 s DX automatic play: commands identical, 354 other sounds identical, effect pitch
  sequences as Pac-Man's. Unit tests OK. Not tested by Tighe yet.

## 2026-12-22 — Sound patch: Pac-Man's effect engine; fruit, ghost, death, credit (sound-build-17)

- Tighe: bring over fruit, credit, ghost eaten, Baby dying, etc.; also curious about Ms. Pac-Man
  (MAME `mspacman` verifies with his `mspacman.zip` alone).
- Mapped Baby Pac-Man's sound commands (video board `$84FB` callers, pinball `$00` credit) and
  Pac-Man's request bits. Ported Pac-Man's effect engine to U29 with the 16 effect records
  from the owner's ROM; background (two voices) and stand-alone (one voice) engines.
- Found and fixed two bugs in testing: stack growth into the voice blocks (also latent in
  sound-builds 10-14) and a death silenced by a stale flag. `sound-build-17_2026-12-22_1621`
  (15, 16 superseded). MAME: Baby Pac-Man's own sounds identical; every Pac-Man effect matches
  the engine model frame by frame. Unit tests OK. Not tested by Tighe yet.

## 2026-12-22 — Sound patch: credit and stack fixes; Ms. Pac-Man hybrid (sound-builds 20, 21)

- Tighe: the credit sound is wrong; keep the pure Pac-Man variant and make a hybrid (Pac-Man
  siren and frightened, Ms. Pac-Man dots and ghost eaten); fix the sound CPU issue if found.
- Credit: Pac-Man's voice 1 takes its frequency one nibble lower than voices 2 and 3; the port
  played it 16x too high. Fixed in the stored records; matches Pac-Man's MAME register trace.
- Stack: Baby Pac-Man's priority-3 frames are kept for its resume (`$E1C0`); the reset now
  happens at `$E1D1`, where nothing is live. sound-build-18/19 (reset on the priority-3 path)
  broke the resume and are superseded.
- Hybrid: Ms. Pac-Man's table read from the owner's `u7` (decrypted in the script; equals
  MAME's decrypted bytes). `make_sound_rom.py --hybrid MSPACMAN BABYPAC PACMAN`.
- `sound-build-20_2026-12-22_1738` (Pac-Man), `sound-build-21_2026-12-22_1738` (hybrid). MAME
  334 s DX automatic play: commands identical; Baby's own sounds identical (33 up to 3 samples
  later); effects exact against the model; stack low point `$F1` over 550 s (17: `$E5`). Unit
  tests OK. Not tested by Tighe.

## 2026-12-22 — Cabinet: sound-build-17 silent

- Tighe wrote sound-build-17's U29 to an MBM2764 (GQ-4x4, verify OK): no sounds on the cabinet.
- Checked in MAME: build 17 touches the same registers as the original and nothing outside RAM
  and ROM; the ROM self-test sum passes. Cause not found yet; asked Tighe for checks that
  separate the chip/socket from the code. Recorded in `docs/design/SOUND_PATCH.md`.

## 2026-12-22 — Cabinet: sound-build-20 works; sounds "overdriven"

- Tighe: sound-build-20 works great in the cabinet but sounds overamplified/overdriven.
- Measured in MAME: not louder than the original and no clipping. Likely cause: uneven sample
  timing in the background engine (gaps of 144 and 384 cycles among 99-cycle samples);
  simulated off-harmonic energy 5-60%, about 1-12% with phase catch-up. Proposal recorded in
  `docs/design/SOUND_PATCH.md`; not built.

## 2026-12-22 — Sound patch: even sample timing; hybrid with Ms. Pac-Man frightened and ghost (22, 23)

- Tighe: make the timing fix on 20; hybrid = Pac-Man sounds except Ms. Pac-Man's scared-ghost and
  ghost-eaten (her dot sound does not line up with the eating).
- Engines rewritten for a fixed sample grid: the frame update in short pieces, each padded on
  the 6803's free-running counter to whole sample periods with exact phase catch-up; volume
  table at `$E8D7`. `sound-build-22_2026-12-22_2001` (Pac-Man), `sound-build-23_2026-12-22_2001`
  (hybrid). MAME: pitch as Pac-Man's; effects exact against the model; Baby's own sounds
  identical (against sound-build-17 on the same game; the run diverged from today's original
  run at 102.6 s, see `docs/design/SOUND_PATCH.md`); stack normal; only new register access is
  reading the counter. Unit tests OK. Not tested by Tighe.

## 2026-12-22 — Cabinet: 20 better than 22; hybrid rebuilt on 20's engine (sound-build-24)

- Tighe: build 20 sounds better than 22; 22 has static when only the siren plays.
- Likely cause: 22's catch-up jumps the waveform after each hold. Reverted the script to
  sound-build-20's engine (22, 23 superseded); hybrid now Ms. Pac-Man frightened + ghost eaten:
  `sound-build-24_2026-12-22_2018`. MAME: Baby's own sounds identical (against 17, same game),
  effects exact. Unit tests OK. Not tested by Tighe.

## 2026-12-22 — Sound patch: Ms. Pac-Man frightened restarts on ghost eaten (sound-build-25)

- Tighe: in 24 the scared-ghost sound drifts from Ms. Pac-Man's when it plays long.
- Her frightened record rises each repeat; in her game the eyes sound interrupts it and it
  restarts. Hybrid now restarts it at each ghost eaten. `sound-build-25_2026-12-22_2036`; MAME:
  restarts within a frame of each `$19`, effects exact, Baby's own sounds identical. Pac-Man
  variant unchanged (= sound-build-20). Not tested by Tighe.

## 2026-12-22 — Sound patch hybrid: Ms. Pac-Man's eyes sound for 2 s (sound-build-26)

- Tighe: after the ghost-eaten sound, play the eyes sound for a fixed 1-3 s, then reset the
  scared-ghost sound.
- `sound-build-26_2026-12-22_2047`: her eyes record for 2.0 s after each ghost-eaten sound,
  then frightened restarts. MAME: timing as designed for all 17 ghosts; records exact; Baby's own
  sounds identical. The siren command ends the eyes early (differs from her game). Pac-Man
  variant unchanged (= sound-build-20). Not tested by Tighe.

## 2026-12-22 — Release: Baby Pac-Man DX Sound 1.0 (sound-builds 20 and 26)

- Tighe accepted sound-build-20 (Pac-Man) and sound-build-26 (hybrid): "Let's make them official".
- `Releases/BabyPacManDX-Sound-v1.0.zip` (script, README, checksums; no ROM data), made by
  `tools/release/make_sound_release_zip.py`; `Releases/SOUND_README.md`; tests added. The packaged
  script reproduces both builds. Tag `sound-v1.0`.

## 2026-12-22 — Sound patch: Pac-Man's eyes sound in the Pac-Man version (sound-build-27)

- Tighe: add Pac-Man's returning-eyes sound to build 20, as done for the hybrid.
- `sound-build-27_2026-12-22_2057`: Pac-Man's eyes record for 2.0 s after each ghost-eaten sound,
  then frightened restarts. Hybrid unchanged (= sound-build-26). MAME: timing as designed,
  records exact, Baby's own sounds identical. Release test now checks the released script
  itself. Not tested by Tighe; Sound 1.0 unchanged.

## 2026-12-22 — Release: Baby Pac-Man DX Sound 1.1 (sound-builds 27 and 26)

- Tighe: "Yes 27 is perfect! Update it!" `Releases/BabyPacManDX-Sound-v1.1.zip` (Pac-Man =
  sound-build-27, hybrid = sound-build-26) replaces the 1.0 zip; tests updated; tag `sound-v1.1`.

## 2026-12-22 — Font comparison, Baby Pac-Man vs Pac-Man (no prompt ID, research only)

- Disassembly conclusion: the Vidiot text routine `$8CEF` draws from a font at `$F252-$F4C1`
  (U12), 39 glyphs of 16 bytes: `0-9`, `A-Z`, blank, `&`, `.`. Character codes map as: `$30-$39`
  digits, `$41-$5A` letters, `$20` blank, `$00-$1F` used directly as glyph numbers. Each glyph is
  two native 8×8 bitmap cells, so 8 wide × 16 tall on the portrait screen.
- Measured from the ROMs: Baby glyphs are 7×10 pixels (Q 8×11), on rows 3-12 of the 8×16 cell.
  Pac-Man (`puckman` `pm1_chg1.5e`/`pm1_chg2.5h`) glyphs are 7×7 in an 8×8 tile. Both use
  2-pixel strokes.
- Comparison sheet in ignored local storage: `artifacts/graphics/font-compare/font_compare.png`.
  Nothing was changed in any ROM or build.
- Follow-up mockups (local only, nothing built or committed): scratch copies of U12 with the font
  at `$F252` replaced by the Namco 8×8 glyphs (from Tighe's `puckman` set), (a) doubled vertically
  to 7×14 at cell rows 1-14 and (b) 1:1 at rows 4-10. Pac-Man has no `&` or `.`, so Baby's `&` was
  kept and the period is a plain 2×2 dot. U12's compensation byte (offset 0) was reset so the
  member sums to `$FF`; without it the Vidiot self-test leaves the screen blank. MAME captures of
  the attract cycle: `artifacts/graphics/font-compare/attract_1..5.png` (original | tall | 1:1).
  The small copyright lines are separate art and do not change.
- Tighe: "make a build using the namco font vertically centered". Built
  `dx-font-build-01_2026-12-22_2329` with new `tools/graphics/apply_namco_font.py` (font read from
  the user's Pac-Man tile ROM at build time; no patch committed). Tighe recalled an `&` and `.` in
  the Namco glyphs: checked Pac-Man, Galaga and Dig Dug. None has `&`; Galaga's period is the same
  2×2 dot already used. The `&` was drawn in the Namco style. MAME attract and a started game show the
  font everywhere text is drawn. Tests: `tests/test_namco_font.py`; full suite 143 OK.
- 2026-12-23, physical observation: Tighe ran sound-build-27 (U29) and dx-font-build-01 (U12) on
  his cabinet: "everything works great!" Recorded in DX_BUILDS.md and SOUND_PATCH.md.

## 2026-12-23 — Pac-Man diagnostic side project (Tighe's Pac-Man board, no prompt ID)

- Physical observation (Tighe): Craftymech's test pattern generator looks good on the Baby Pac-Man
  monitor, so the red-text ringing is on the Vidiot side.
- Tighe's Pac-Man board shows garbled background tiles. MAME `pacman` VRAM dumps were re-rendered
  (renderer 0 px different from MAME) under fault models. Best match: tile code bits 0-3 read as
  0. See `docs/design/PACMAN_DIAGNOSTIC.md`.
- New `tools/pacman_diag/make_tile_id_rom.py`: a tile ROM whose tiles show their own hex code;
  checked in MAME. `tile-id-build-01_2026-12-23_1654`, 5E SHA-256 `83718ef1…64cc`, CRC32
  `fde923f7`.
- Pac-Man diagnostic: found Midway's assembly drawing (manual p.33) and marked 4K, 4L, 4N, 5E on
  it for Tighe (ignored `artifacts/pacman-diag/evidence/board_4K_marked.png`). Noted that a passed
  power-up RAM test would point past 4K toward the video read path (4D 74LS273); hypothesis only.
- 2026-12-29: NORMAL menu and stealth version (Tighe's request). Found two hardware limits:
  the Vidiot cannot see Start, and it has no battery RAM. Tighe chose a joystick code, PUSH
  RIGHT TO SAVE, NORMAL at power-on, and NORMAL in both versions. Built `dx-build-15` (menu
  version, NORMAL) and `dx-build-17` (stealth: code read at the interrupt's stick store `$A0F1`,
  menu opened at the attract path `$829E`). `dx-build-16` is superseded (save line left on the
  attract screens). MAME: code, save, timeout, coins during the menu, fast taps, wrong order,
  two players and in-game code all as designed. Validator: only the release's accepted attract
  timing failure. 145 tests OK. See `docs/design/DX_BUILDS.md`.
- 2026-12-29: MAME test sets for Tighe: `dx-font-build-02` (dx-build-15 + Namco font) and
  `dx-font-build-03` (dx-build-17 + Namco font), each with sound-build-27 and sound-build-26, in
  ignored `test-sets-01_2026-12-29_1847/` (new `tools/mame/make_test_sets.py`, which checks every
  input against its build's recorded hash). Fixed `apply_namco_font.py`: it reused an existing
  font build whenever U12 matched, which would have handed back dx-build-14's set; it now also
  requires the same base build, and its description names the base. MAME: all four sets show the
  Namco font on the menu and run the chosen U29 (sound CPU ROM hashes match). The font U12 is
  byte-identical to dx-font-build-01's.
- 2026-12-29: Tighe found a bug (MAME, dx-build-14 and later): on the Pacscalator screen a ghost
  rides down instead of Baby, and an eyes sprite moves along the top; directional-eyes-build-01
  is correct. Disassembly conclusion: the Pacscalator is `$96A4` (called from `$90F3` when
  `$602C` bit 4 is set). Its animation writes sprite 0 through `$A016` -> `$BC66` (the hooked
  sprite-table writer), then writes the next byte straight to the VDP. Hypothesis, not yet
  confirmed: the eyes shadow/display step from the later eyes builds takes over sprites 0-13
  there. The autonomous player (bpdx0026) did not reach the screen in 40,000 frames on either
  build, so, as Tighe asked, a trace script for his own play was written instead
  (`tools/mame/pacscalator_trace.lua`).
- 2026-12-29: Pacscalator fix. Tighe chose a fix without a trace. The escape sequence's
  `JSR $96A4` at `$911A` now runs with the eyes display step standing aside (SPAUSE, new
  `eyes_rotate2.asm` + `pacscalator_fix.asm`). Builds: `dx-build-18` (menu, NORMAL) and
  `dx-build-19` (stealth); font builds 04/05; `test-sets-02`. A forced Pacscalator (test-only
  `$602C` bit 4 after 300 frames of maze play) showed the bug in dx-build-14 and Baby riding
  down in 18 and 19. Validator: only the release's accepted attract timing failure. 146 tests OK.
- 2026-12-30: Prompt 0365 (Tighe): typeface clarification. Acknowledged that the ordinary 8×8
  alphabet/numeral bitmaps are a typeface (37 CFR § 202.1(e), read on copyright.gov; the 1988/1992
  Copyright Office decisions and Compendium § 313.3(D) could not be read here, as the PDFs are
  scans). Corrected the earlier description of the font as proprietary Namco artwork. No changes.
- 2026-12-30: Font sheet. Tighe will edit the font as a PNG and use it as the source; Pac-Man ROMs
  are then needed only for sound. New `tools/graphics/font_sheet.py` (export/check) and
  `apply_namco_font.py --sheet`. Exported `artifacts/font-sheets/dx_font_from_font-build-01.png`
  (ignored) from the cabinet's U12; building it back gives the identical U12 and MAME archive.
  151 tests OK. Waiting for Tighe's edited sheet.
- 2026-12-30: Tighe's font sheet `specs/graphics/dx_font.png` (only the `&` changed) is now the
  font builder's default source. Built `dx-font-build-06/07/08` on dx-builds 14/18/19 (one U12,
  `7854fb5e…`; differs from the cabinet's font U12 only in the `&` cell and `$E000`) and
  `test-sets-03_2026-12-30_1007` with sound-builds 27/26. 152 tests OK. Not checked on screen.
- 2026-12-30: DX 1.1 release candidate for Tighe's review. Patches for dx-font-build-07 (menu) and
  -08 (stealth), verified to reproduce the builds. `Releases/BabyPacManDX-v1.1.zip` (`ee7d0b276ced…`)
  with `patches/menu/` and `patches/stealth/`, a 1.1 `Releases/README.md`, and updated
  `patches/README.md` and `README.md`. MAME: both versions boot and show the new font and `&`.
  156 tests OK. Not tagged, not pushed, not cabinet-tested.
- 2026-12-30: Tighe accepted DX 1.1 (MAME) for release; tagged `v1.1` at the release commit plus
  this note. Not pushed (Tighe pushes). Not cabinet-tested.
- 2026-12-30: Speed-mode research (`docs/design/SPEED_MODE_RESEARCH.md`). pacmanf/mspacmnf
  differ from Pac-Man only in `pacfast.6f` (2 bytes); `$180B` makes Pac-Man skip the dot delay
  and speed pattern. MAME: Pac-Man 2.000 px/frame in both fast sets (0.89-0.90 normal); the red
  ghost is unchanged (0.92-0.94). No ghost boost.
- 2026-12-30: DX 1.2 stealth version, `dx-build-21_2026-12-30_1236` (spec `dx_14.json`), font build
  `dx-font-build-10_2026-12-30_1237`, test sets `test-sets-04_2026-12-30_1241`. Settings menu
  (FRUIT, VIDEO ONLY MODE, SPEED, EXIT MENU; cyan names, yellow `< >` choice, gray other; exit only
  by EXIT MENU), FAST speed (Baby 2 px per frame, ghosts unchanged), font characters `< > / -`
  (sheet cells 39-42, drafts; generated `font_extra_glyphs.asm`). dx-build-20 superseded (menu moved
  U, which the interrupt uses; menu hung). MAME: menu, settings, game start, FAST (2 steps per
  moving frame, dots eaten), FRUIT both ways, interrupt longest 11,421/14,915 in FAST, validator
  only the accepted failure. 158 tests OK. Noted: earlier test runs used Tighe's ~/.mame nvram.
- 2026-12-30: Tighe accepted the DX 1.2 stealth version after MAME testing ("everything looks
  perfect!! I accept all the changes"): dx-font-build-10 (dx-build-21 + font sheet), including the
  draft `< > / -` glyphs. Not packaged as a release; not cabinet-tested.
- 2026-12-30: DX 1.2 release, as Tighe asked ("add the releases of 1.1 and 1.2 ... notes for the
  code to enter the menu and that we have swtiched to the updated font"). Patches for
  dx-font-build-10; `Releases/BabyPacManDX-v1.2.zip` (`665cb76e86c4…`; Menu = 1.1's dx-font-build-07,
  Stealth = dx-font-build-10) with RELEASE_NOTES.txt; new `Releases/RELEASE_NOTES.md`; README,
  patches/README and top README now 1.2. 1.1 zip unchanged. 161 tests OK. Tagged `v1.2`; not
  pushed; not cabinet-tested.
- 2026-12-30: Correction to the DX 1.2 release entry above: the test count was 163 OK, not 161.
- 2026-12-30: Research for Tighe's questions on the link and MPU battery RAM
  (`docs/design/MPU_BATTERY_RAM_AND_SCORE_LINK.md`). MAME: per dot the Vidiot sends `$B1` and
  the MPU answers `$D1` (hypothesis: the MPU keeps the score; the Vidiot's display follows the
  `$D0-$D3` increments). MPU battery RAM is a 5101L 256 x 4 (MAME driver byvid.cpp); after
  power-up 202 of 256 cells were used in 40,000 frames, 54 untouched (not proven unused). No
  known command lets the Vidiot store a value there and get it back.
- 2026-12-30: Research on TI-99/4A Pac-Man ghost eyes (`docs/design/TI99_PACMAN_GHOST_EYES.md`),
  using Tighe's `Pac-Man.rpk` and the WHTech MAME `ti99_4a` set (downloaded at his request; not
  committed; `*.rpk` added to `.gitignore`). MAME 0.276, read-only Lua: Graphics II bitmap,
  five sprites only in a fixed order; the eyes are white pixels drawn into the background
  bitmap under holes in the ghost sprites, in four directions. A proposal for DX is listed with
  its open questions; nothing built.
- 2026-12-30: Bitmap-eyes feasibility for DX (appended to `docs/design/TI99_PACMAN_GHOST_EYES.md`).
  MAME on dx-build-21, read-only: Baby's pellet test reads the bitmap (`$BF80`, from `$AA15`;
  pixel at Baby's centre; `$603E` pellet count), and `$9609` reads every pellet to save the
  pellet state; both need guards. Eye bytes: average 9.6, at most 22; 88 of 110,308 already
  white ink; recoloring white changes other visible pixels in 11% of bytes (1.2 px average).
  Proposed a staged MAME-only experiment; nothing built.
- 2026-12-30: Bitmap-eyes experiment, first round (Tighe: "yes start with you experiment", plus
  the hybrid two-sprite/two-bitmap idea, save-and-restore and his color rule). Interrupt length
  measured on dx-build-21 (NORMAL p99 9,024, max 13,371; FAST p99 9,973, max 14,977 of 14,915).
  New maze pack with one-byte cell numbers (`maze_pack2.asm`, `maze_pack_02.json`,
  maze-pack-build-04): VRAM identical in all 22 maze screens; +75 cycles per maze draw, so the
  replay is not frame-identical; 998 more bytes free. dx-build-22 = DX 1.2 stealth on it
  (`dx_15.json`). dx-build-23 (`dx_16.json`, eyes_hybrid/eyes_bitmap/eyes_copy_06): far too
  slow (interrupt up to 40,461 cycles, about 1,000 frames over), so not usable; its checker
  counts are not trustworthy. 163 tests OK. Nothing for the cabinet.
- 2026-12-31: Bitmap-eyes experiment, faster versions (Tighe: "yes go ahead with the faster
  version"). dx-build-24 (eyes_bitmap2: byte lists, one bitmap redraw per frame), -25
  (eyes_bitmap3, eyes_copy_07: put back at table copies), -26 (eyes_bitmap4: ink-only color
  restore for blinking energizers, no overlapping bitmap eyes; guards moved into the dead
  $BB28-$BB5E). MAME checker on -26: NORMAL 1 pixel fault (unexplained), FAST none; but about
  2% of game frames overrun the interrupt (p99 15,479, max 21,921). 0 bytes free. Not yet for
  Tighe's look test. 163 tests OK.
- 2026-12-31: Tighe's column check as dx-build-27 (eyes_bitmap5.asm, dx_20.json; pieces in $FF fill
  $9FEA/$BFED/$E346): worse than the exact check (median interrupt +1,000 cycles, 780/1,072
  frames over, many more bitmap ghosts; stack reached $63BF, next to the strip counts). Kept as a
  record; dx-build-26 stays the base. 163 tests OK.
- 2026-12-31: Ghidra decompile of TI-99/4A Pac-Man (Tighe: "create a gyhidra script that does not
  use AI ... how many times a second does the ti-99 version update the screen"). Generated TMS9900
  SLEIGH (tools/ghidra/tms9900), seeds from unidasm (tools/analysis/ti99_seeds.py), SeedTI99/
  FixTI99Flow/ExportTI99 scripts, pipeline tools/analysis/decompile-ti99-pacman.sh; listing check
  against unidasm: 2,266 compared, 0 disagree. Finding: the eyes are flipped (XOR) into the bitmap
  by >7028 via the drawing routine >7096 (mode >F142, 4-row patterns at >771E), erased by flipping
  again, no color change; ghosts move about 11.4 times a second (screen 60 Hz). Not committed:
  cartridge, outputs.
- 2026-12-31: XOR bitmap eyes (Tighe: "yes try the XOR method for the eyes"): eyes_bitmap6/7.asm,
  dx_21-23, dx-build-28/29/dx-build-30_2026-12-31_0220. MAME checker on dx-build-30_2026-12-31_0220 (36,836 / 36,845 game frames, NORMAL/FAST):
  0 pixel and 0 color faults; 219 / 575 frames over the interrupt budget (DX 1.2: about 1 in
  27,000). Fixed a put-back race (BEALL now masks IRQ). 163 tests OK. MAME only, for Tighe's look
  test.

## 2026-12-31: YouTube Short recording script

- Tighe asked for a script to record dx-build-30 (XOR bitmap eyes) in MAME with the Pac-Man
  sound ROM, for a YouTube Short.
- Added `tools/mame/record_short.sh`. It builds U29 with `tools/sound/make_sound_rom.py`
  (DX Sound 1.1, Pac-Man version) from `roms/puckman.zip` into a new session folder, records
  with MAME `-aviwrite`, then writes `short.mp4`: 5x nearest-neighbour (1080x1400) on a black
  1080x1920 frame, H.264 CRF 14, AAC 256k, loudnorm -14 LUFS. `--from/--to` trim; `--recut`
  makes a new cut from a session's raw.avi; cuts are never overwritten; hashes in launch.txt.
- Test (runtime observation): a 25 s unthrottled run with scratch nvram/cfg gave a 1080x1920
  H.264/AAC 48 kHz stereo file, mean -14.3 dB, peak -1.5 dB; the frame layout was checked.
  Not done: Tighe's own recording.

## 2026-12-31: DX font on the XOR eyes build

- Tighe: the latest build "has the old font". Cause: the font is a separate step
  (`tools/graphics/apply_namco_font.py --base`), and the bitmap-eyes builds dx-build-22 to 30
  were never put through it (DX 1.2's dx-font-build-10 = dx-build-21 + dx_font.png).
- Made `dx-font-build-11_2026-12-31_0908` = dx-build-30 + `specs/graphics/dx_font.png`.
  Verified: only U12 changed (459 bytes, $E000 checksum byte and the font table $F252-$F4C1),
  the table is byte-identical to dx-font-build-10's, the U12 sum is $FF; all other ROMs
  identical to dx-build-30. MAME title screen checked (runtime observation).
- `tools/mame/record_short.sh` now defaults to dx-font-build-11.
- Not rerun: the 40,000-frame eyes checker (the font table is data the eyes code does not use).

## 2026-12-31: XOR eye colors explained; maze 3 ghost house blocks to the dot color

- Tighe asked why XOR eyes are yellow (maze 1), black (maze 2), cyan (maze 3). Findings (MAME):
  - XOR eyes show the ink of the 8x4 color block they land in. Maze 1 and 2 corridors carry
    slot 0 (dot color); maze 3's corridors do too, but the ghost house and the area just around
    it are slot 1 (cyan). My first "82% cyan" figure was biased: the test never moved Baby, so
    the ghosts stayed at the house. Corrected to Tighe.
  - The black eyes are eye sprites lost to the 4-per-line limit: new bitmap eyes starve while
    a slotted ghost moves every frame (BMOVES 1), and BMAX 2 cannot cover three ghosts plus
    Baby on one line. Not fixed yet.
  - A held body is display only: in a game the only VDP status read ($A03D) is discarded at
    once (runtime observation, original ROMs, 19,000 frames; disassembly), so no collision use.
  - The fruit loses layers when three ghost bodies share its lines; DX 1.2 does it too
    (402 vs 808 of about 17,300 fruit frames, automatic play).
  - Maze 3's slot codes equal the original ROM's; its 52 empty slot-2/3 (red) corridor blocks
    were empty in the original too.
- Added `tools/graphics/recolor_maze_blocks.py` and `specs/graphics/maze_color_blocks_01.json`
  (Tighe: "change the blocks inside the ghost house where ghost eye would appear to the dot
  color"): 20 empty maze 3 house blocks (10 stored, mirrored) slot 1 -> 0.
  `dx-color-build-01_2026-12-31_1024` = dx-font-build-11 + that: U12 4 bytes ($E378 table and
  $E000 checksum byte).
- Verified in MAME (maze VRAM dumps, levels 1, 2, 3, 6, 9, 12, 15 vs dx-font-build-11): levels
  1 and 2 identical; maze 3 levels differ in exactly the 80 color bytes of the 20 blocks, now
  ink white on black; patterns identical. Bitmap-eye bytes in the maze 3 test: white 864 ->
  4,292, cyan 4,048 -> 620.
- `tools/mame/record_short.sh` defaults to dx-color-build-01. Not done: Tighe's look test.

## 2026-12-31: maze color cleanup for XOR eyes (dx-color-build-02)

- Tighe accepted the cleanup proposal (`artifacts/graphics/maze-ink/maze-ink-cleanup-proposal.png`):
  "Looks good, let's make this change."
- `specs/graphics/maze_color_blocks_02.json`: every stored color block that never holds a pixel
  (itself or its mirror) in MAME VRAM dumps of DX 1.2 stealth (dx-font-build-10) on levels 1-7,
  10, 16, each open / closed / earned, cell columns 4-29, moves to slot 0 (dot color): maze 1
  156 blocks, maze 2 62, maze 3 50. `tools/graphics/recolor_maze_blocks.py` now takes several
  mazes per spec, each entry with its current slot (checked before writing).
- `dx-color-build-02_2026-12-31_1128` = dx-color-build-01 + that: U12 93 bytes (tables $E420,
  $E4C8, $E378 and $E000). No code, no free ROM, no cycles.
- Verified in MAME:
  - all 16 levels x open / closed / earned (48 dumps) vs dx-color-build-01: patterns identical;
    color bytes differ only in the moved blocks (624 / 248 / 200 per maze), all the level's dot
    color; no moved block holds a pixel;
  - 40,000 frames automatic play, NORMAL and FAST: no game pattern write into a moved block
    except the text routine ($8D6E); the text sets its own colors ($8D10): the ink under every
    text pixel in moved blocks is identical to dx-color-build-01 (20,000 frames each);
  - bitmap-eye inks, forced-level test: maze 2 dark yellow 692 -> 375, white 7,776 -> 8,121;
    maze 1 unchanged (its eyes there never reached moved blocks); maze 3 almost unchanged.
- First guard run reported 0 flips: my generated Lua table was `local` to its file (no lookups
  worked). Fixed and rerun; numbers above are from the fixed run.
- New pictures: `artifacts/graphics/maze-ink/mazes-1-3-ink_dx-color-build-02.png`.
- `tools/mame/record_short.sh` defaults to dx-color-build-02. Not done: Tighe's look test.

## 2026-12-31: FLICKER LESS / MORE in the stealth menu (dx-build-31 -> dx-color-build-04)

- Tighe: a menu option FLICKER, LESS = white dots on maze 1 levels + background (XOR) eyes,
  MORE = yellow dots + DX 1.2's eye rotation; "can we do the menu option I discussed?"
- New sources (old ones kept): `settings_menu2.asm` (fourth setting SFLICK $62F4, 0 LESS after
  power-on, 1 MORE; SROW moved to $62EF; rows 40 lines apart), `eyes_hybrid2.asm` (MORE: COMPOSE
  skips BSEL, BEYES not called, PUTALL rotates the eyes sprites as eyes_rotate2.asm),
  `flicker_dots.asm` (hook $92E9 LDD ,X++ / PSHS D in the maze drawer; PALX in the $BFED fill
  turns slot 0 $B1 into $F1 when LESS; $B1 is slot 0 on exactly levels 1, 4, 7, 10, 13, 16).
  Spec `specs/graphics/dx_24.json`. Free after: 7 bytes in $CD90-$DF8F, plus $9FEA (22), $E346
  (45), $BB4A (21) unused.
- Builds: dx-build-31_2026-12-31_1200 -> dx-font-build-12 -> dx-color-build-03 (blocks 01) ->
  `dx-color-build-04_2026-12-31_1200` (blocks 02), MAME archive
  4e689c934629c41e6ebd924ce53f339171a65b65548d2a54e4fa1b886aba896e.
- Verified in MAME (runtime observation):
  - menu driven by the joystick code: FLICKER row drawn (picture
    `artifacts/graphics/flicker-menu/menu-flicker-more.png`); Right sets $62F4 = 1, Left 0;
    other settings unchanged; EXIT MENU leaves;
  - 6,000-frame games: menu not opened and LESS: maze 1 dot bytes ink $F (white), bitmap slots in
    use 440 / 448 frames; MORE: ink $B (light yellow), 0 bitmap frames, sprite 9 shows ghosts
    2,3,0,1 in turn every frame (`game-less-vs-more.png`);
  - LESS, XOR checker 40,000 frames: 0 pixel / color / position faults, tick_gap 0, over 14,915:
    130 (NORMAL) / 674 (FAST), p99 13,920 / 15,666;
  - MORE, timing 40,000 frames (setting poked, test only): over 14,915: 0 / 1, median 4,420 /
    4,511, p99 9,969 / 11,208, max 12,537 / 15,524.
- 163 unit tests OK. `tools/mame/record_short.sh` defaults to dx-color-build-04. Not done:
  Tighe's play test; no cabinet test.

## 2026-12-31: DX 1.3 packaged

- Tighe: "The version needs to be updated in the menu to 1.3 once I approve the changes. I approve
  the changes, package this up as version 1.3".
- `settings_menu3.asm` (title "BABY PAC-MAN DX 1.3"), spec `dx_25.json` -> dx-build-32_2026-12-31_1231
  -> dx-font-build-13 -> dx-color-build-05 (blocks 01) -> `dx-color-build-06_2026-12-31_1231`
  (blocks 02) = DX 1.3 Stealth. Verified: it differs from the approved dx-color-build-04 in two
  bytes only, U11 $DABB '2' -> '3' and U11's checksum byte $C000; every Vidiot chip sums to $FF;
  MAME menu picture reads 1.3; the FLICKER menu test gives the same results as on build 04.
- Menu version unchanged (dx-font-build-07, as 1.1 and 1.2).
- Patches: `patches/dx-color-build-06_2026-12-31_1231/` (make_patches.py: reproduced exactly).
- `Releases/BabyPacManDX-v1.3.zip` (SHA-256 3cae9f4fcbfa017cf4d1e8b6b995d2749bc2c55f46eae50c0a97a61ff7dc3cb2) by `tools/release/make_release_zip.py`;
  README.md, RELEASE_NOTES.md, CHECKSUMS.txt and the top README updated. Independent check:
  the zip's patches applied to the original set reproduce both builds byte for byte. Stealth
  1.2 -> 1.3: all four chips change.
- Not done: cabinet test of 1.3; push and GitHub release (Tighe).
- Correction (same day): the 1.3 commit 7851ff7 was made with one unit test failing (my command
  did not stop on it). Release12Tests compared the 1.2 zip with Releases/CHECKSUMS.txt and
  required patches/README.md to describe 1.2, both now 1.3's. Fixed as 1.1's tests were at 1.2:
  those "current release" checks moved to a new Release13Tests; patches/README.md updated for
  1.3 (folders, tag link, SHA-256 table). 169 tests OK; the release zip is unchanged. Tag v1.3
  moved to the fix commit (never pushed).
