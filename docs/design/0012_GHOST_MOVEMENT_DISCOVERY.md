# Original ghost movement discovery

Prompt: `BABY-PAC-MAN-DX-TIGHE-USE-ONLY-INCREMENTAL-NO-REUSED-UNIQUE-PROMT-ID-0012`

Date: 2026-12-13 (America/New_York)

## Result

The original set-1 MC6809 program has four compact, four-byte ghost records at
`$6015-$6024`. Each record contains direction, maze-record index, native VDP Y and
native VDP X. The coordinates are the live TMS9928A sprite attribute table values,
not a separate abstract position system.

The game does not call one conventional `update_ghost(actor *)` function. It has
four substantially duplicated, ghost-specific update blocks inside the large video
IRQ state machine at `$A03D-$BC5A`. Those blocks share VDP access, reverse-direction,
target preference and fallback-direction subroutines at `$BC5B-$BECA`.

Speed is not a scalar in each four-byte record. The original program combines the
global video IRQ counter at `$6002`, per-ghost activity/slow flags at `$6008`, and
two per-ghost bit planes at `$6012` with one- or two-pixel coordinate updates.

These findings are verified from original instructions and corroborated by a
bounded, read-only MAME RAM trace. Generated C was used only as a navigation aid.

## Evidence boundaries

- **Verified original ROM:** instruction bytes, operands and control flow from the
  prepared set-1 Vidiot image, independently viewed with Ghidra and F9DASM.
- **Verified automated-analysis correction:** the raw `$835F-$8368` bytes are five
  big-endian addresses and are now seeded as a pointer table with exact-value checks.
- **Runtime corroboration:** MAME 0.276 observations of original code after authentic
  coin, start and joystick inputs; the script read CPU RAM and did not write CPU RAM.
- **Historical research lead:** structural comparison with the surviving Muncher
  Z80 listing. It is not evidence that Baby Pac-Man uses identical code or behavior.
- **Unresolved:** semantic names for several mode bits and complete ghost targeting
  personalities remain hypotheses and are deliberately not assigned.

## VDP-to-RAM chain

Reset establishes `DP=$40`, so direct-page operands `$00/$01` in the gameplay code
address the TMS9928A ports at `$4000/$4001`.

`$BC5B` writes a low VRAM address and then `$1B` to the VDP control port before
reading the data port. `$BC66` writes a low address and then `$5B`, the write form of
page `$1B`, before writing the data byte. The movement code therefore accesses the
sprite attribute table at VRAM `$1B00`, whose entries are Y, X, pattern and color.

The mapping is directly visible in the original blocks:

| Actor | Read/update block | SAT Y/X offsets | RAM Y/X | Final block range |
|---|---:|---:|---:|---:|
| Ghost 0 | `$AA81` | `$00/$01` | `$6017/$6018` | `$AA81-$AE4E` |
| Ghost 1 | `$AE51` | `$04/$05` | `$601B/$601C` | `$AE51-$B22C` |
| Ghost 2 | `$B22F` | `$08/$09` | `$601F/$6020` | `$B22F-$B614` |
| Ghost 3 | `$B617` | `$0C/$0D` | `$6023/$6024` | `$B617-$BA95` |
| Player | `$BA98` | `$10/$11` | `$6006/$6007` | `$BA98-$BAA3` |

For example, `$AA81` calls `$BC5B` for offsets 1 and 0, stores the results at
`U+$18/U+$17`, then the same block calls `$BC66` with B=0 or B=1 whenever it changes
the corresponding coordinate. The three following blocks repeat that relationship
with offsets 4/5, 8/9 and `$0C/$0D`.

## Ghost actor records

`U` is `$6000` during gameplay. All four records have the same layout:

| Record offset | Meaning | Verification |
|---:|---|---|
| `+0` | Direction | Only `$10/$20/$40/$80` observed; consumed by coordinate and reverse-direction logic |
| `+1` | Maze-record index | Multiplied by 10 before indexing `[$603C]` |
| `+2` | Native VDP Y | Mirrored from/written to SAT Y |
| `+3` | Native VDP X | Mirrored from/written to SAT X |

| Actor | Base | Direction | Maze index | Y | X |
|---|---:|---:|---:|---:|---:|
| Ghost 0 | `$6015` | `$6015` | `$6016` | `$6017` | `$6018` |
| Ghost 1 | `$6019` | `$6019` | `$601A` | `$601B` | `$601C` |
| Ghost 2 | `$601D` | `$601D` | `$601E` | `$601F` | `$6020` |
| Ghost 3 | `$6021` | `$6021` | `$6022` | `$6023` | `$6024` |

Direction encoding in native VDP axes is:

| Value | Coordinate effect | Opposite proved at `$BC6F` |
|---:|---|---:|
| `$10` | Y decreases | `$20` |
| `$20` | Y increases | `$10` |
| `$40` | X increases | `$80` |
| `$80` | X decreases | `$40` |

The table intentionally avoids screen-oriented names because cabinet rotation can
make left/right/up/down labels ambiguous. `$BC6F` explicitly compares the two
opposite pairs, and MAME showed coordinate changes matching all four encodings.

## Timing and movement fields

### `$6002` — video IRQ counter

`INC $02,U` at `$A074` advances this byte once per video IRQ. Each ghost block masks
or shifts its low bits to decide whether an inactive, released or slowed actor may
advance on that interrupt.

### `$6008` — activity/release and slow flags

The four blocks use different masks:

| Actor | high activity/release mask used by block | low conditional half-rate mask |
|---|---:|---:|
| Ghost 0 | special/early-active path; `$80` is tested elsewhere | `$08` |
| Ghost 1 | `$40` | `$04` |
| Ghost 2 | `$20` | `$02` |
| Ghost 3 | `$10` | `$01` |

The exact gameplay meaning of every high-bit condition is not yet proved, so the
persistent name is `GHOST_ACTIVITY_SLOW_FLAGS`, not a more specific mode name.

### `$6012` — two per-ghost mode bit planes

The high masks `$10/$20/$40/$80` cause the corresponding movement block to apply a
second increment or decrement, producing a two-pixel step. The low masks
`$01/$02/$04/$08` are set in collision/eaten-state transitions and also affect
collision or sprite behavior. A normal, non-energized MAME sample left `$6012` at
zero, so names such as “tunnel,” “eyes” or “frightened” are not yet justified for the
whole byte.

### `$6009` — turn phase flags

Each block toggles its actor-specific bit when a selected direction changes before
committing direction and maze index. The precise higher-level timing purpose is not
yet proved; `GHOST_TURN_PHASE_FLAGS` is intentionally neutral.

## Maze collision and direction selection

`$603C/$603D` is a big-endian pointer to the current maze movement records. MAME
observed `$8028` after gameplay initialization. The four maze entry points are:

| Actor | Entry | Operation |
|---|---:|---|
| Ghost 0 | `$AAA2` | `LDX [$3C,U]`; multiply `$6016` by 10; index record |
| Ghost 1 | `$AE98` | same operation using `$601A` |
| Ghost 2 | `$B29D` | same operation using `$601E` |
| Ghost 3 | `$B685` | same operation using `$6022` |

Within each ten-byte record, offsets 0 and 1 are coordinate boundaries used to
clamp or advance the moving coordinate. Route entries are read from offsets 2-5 or
6-9. `$600F` selects the route group by contributing either 0 or 4 to those offsets.
The selected route byte becomes the next maze-record index while B carries the
selected direction; the ghost-specific commit path stores both fields.

The shared subroutines are:

| Address | Verified role |
|---:|---|
| `$BC6F` | Reject a candidate that reverses the current direction |
| `$BCBB` | Compare shared target/player coordinates and obtain the preferred route candidate |
| `$BD15` | Choose an available fallback using priority tables at `$BF20-$BF7F` |
| `$BDD2` | Try a target-directed available turn, then use a fallback path |

Shared scratch used by these routines is `$600A` current-ghost X, `$600B`
current-ghost Y, `$600F` route-set selector and `$6010` axis/direction preference.
`$BCBB` compares that ghost position with `$6006/$6007`, normally the player's
VDP Y/X. Some special paths temporarily replace the player coordinates with a
synthetic reference point, perform selection, then restore them from SAT offsets
`$10/$11`. This proves a common selection mechanism, but not the full semantics of
every ghost-specific target path.

## Shared versus individual routines

The original organization is a hybrid:

- **Individual/inlined:** release timing, special maze cases, target preparation,
  collision handling, coordinate advance and VDP writes are repeated in the four
  large blocks.
- **Shared:** VDP byte access, reverse-direction checking, preferred-axis selection,
  fallback priority selection and target-directed selection are conventional
  subroutines.
- **Not split artificially:** all four large blocks remain labels inside the genuine
  `$A03D-$BC5A` IRQ function. They were not forced into C-style function boundaries.

## `$835F` dispatch and `$8369`

The caller at `$82DD-$82EC` loads X=`$835F`, clamps `U+$39` to 0-4, doubles it and
executes `JSR [A,X]`. The ten raw bytes at `$835F` are therefore five words:

| State | Table address | Target |
|---:|---:|---:|
| 0 | `$835F` | `$83EB` |
| 1 | `$8361` | `$8369` |
| 2 | `$8363` | `$847A` |
| 3 | `$8365` | `$844B` |
| 4 | `$8367` | `$844B` |

F9DASM's linear pass renders those bytes as instructions beginning with `SUBD`, but
that conflicts with the verified indexed call. The pipeline now defines the words
as checked `pointer16` data and recovers all four handler entry points.

`$8369-$83EA` is coherent setup-state code: it loads initial assets, services the
state/status byte at `$6090`, advances `U+$39` and returns. It is relevant to entry
into the gameplay execution path, but it is not a ghost movement routine. The
earlier heuristic evaluation's credible code lead at `$8369` is thus resolved
without adopting Heuristic Code Finder or misclassifying the table itself as code.

## Bounded MAME corroboration

A temporary Lua trace ran the original game for 5,400 frames, drove only named coin,
start and joystick inputs, and observed the listed RAM locations. It made no CPU RAM
writes and did not inject states or protocol commands.

Observed results:

- `$603C/$603D` changed to `$80/$28` at frame 4,873.
- Initial actor coordinates appeared at frame 4,947 in the four identified records.
- Direction fields used only `$10/$20/$40/$80`, and their coordinate effects matched
  the instruction-derived table.
- Maze indexes changed at turns, including `$6016=$1A`, `$601A=$1B` and
  `$601E=$1B` in the bounded sample.
- `$6008` progressed `$00 -> $40 -> $60 -> $70` at frames 5,092, 5,188 and 5,284,
  coinciding with release of ghosts 1, 2 and 3.
- `$6012` remained zero in this normal sample, so special-mode meanings were not
  inferred from it.

This corroborates original ROM behavior in MAME only. It does not establish physical
cabinet timing or compatibility.

## Muncher research lead

The surviving [Muncher source listing](https://www.ballyalley.com/ml/ml_source/Munch.asm)
describes itself as a byte-for-byte match to the binary but also says that commenting
and routine identification were incomplete. The broader
[Bally Alley source index](https://www.ballyalley.com/ml/ml_source/ml_source.html)
likewise presents it as a historical disassembly resource.

A bounded inspection found a useful structural similarity:

- `L23C0` starts a four-actor loop at IX=`$4F0D`.
- `L2629` advances IX by `$15`, establishing a 21-byte actor stride.
- `L256A` updates coordinate bytes at offsets `+0/+1` using fractional bytes at
  `+7/+8` and signed/fixed-point motion fields at `+9..+12`.
- The actor flags at `+0D`, target fields at `+0E/+0F` and state/counter fields at
  `+10..+14` participate in movement and collision with the player at `$4F00`.

This supports only the architectural research lead that an earlier Bally Pac-style
program also used four actor records, frame-driven movement, targets and shared
movement logic. Baby Pac-Man's compact four-byte records, shared scratch, ten-byte
maze records and repeated MC6809 blocks are materially different. No Muncher address,
field meaning or algorithm is treated as proof about Baby Pac-Man.

## Persistent analysis changes and validation

`analysis/ghidra/vidiot_set1_symbols.tsv` now preserves the verified RAM symbols,
ghost block labels, shared routine names and setup dispatch table. `SeedVidiot.java`
now supports an idempotent `pointer16` seed that:

1. verifies the original big-endian word against the expected target;
2. refuses to replace an overlapping instruction;
3. defines pointer data and a target reference; and
4. preserves existing user symbols/comments under the established rules.

The change was first run on a copy of the persistent Ghidra project under `/tmp`,
then through the normal persistent command:

```text
make decompile-vidiot
```

The stable persistent result was 115 discovered functions, 115 successful exports,
zero failures, 13,966 executable bytes, 812 data bytes and 17,990 unclassified bytes.
The initial three-pass dispatch-recovery convergence run took 48.158 seconds. A
final stable incremental validation took 17.550 seconds, including 5.575694 seconds
for analysis and 5.633660 seconds for export. The increase from the Prompt 0008
baseline is an evidence-supported result of the verified setup dispatch, not a
coverage-seeking scan of unknown ROM.

The original archive remains unchanged at SHA-256
`e9048fce81fb549e6bf9e8d8cedc72619b1f4f48cb5ea93f4b511aa5505cfb09`.
Generated C, complete disassembly, Ghidra databases and original ROM material remain
excluded from Git.

## Unresolved fields and questions

- Exact semantic names for each `$6008`, `$6009` and `$6012` bit.
- Which normal, frightened, eaten/eyes, tunnel or release states select one- versus
  two-pixel movement in every maze and level.
- Full meanings of maze-record bytes 0/1 beyond verified coordinate boundaries, and
  the semantic identity of the two route groups.
- How each ghost-specific block chooses normal versus synthetic `$6006/$6007`
  reference coordinates and `$6010`, including whether those differences amount to
  distinct personalities.
- Runtime behavior under an energized, collision and eyes-return trace.

## Recommended next task

Trace and annotate the four target-generation regions beginning near `$AC18/$AD6A`,
`$B002/$B0E4`, `$B40A/$B4EC` and `$B7EA/$B8CC`, then capture intersections in normal
and energized play. The focused goal should be to explain temporary synthetic
reference writes to `$6006/$6007` and preference writes to `$6010` before calls to
`$BCBB/$BDD2`; that is the next specific step toward the original ghost AI without
replacing or redesigning it.
