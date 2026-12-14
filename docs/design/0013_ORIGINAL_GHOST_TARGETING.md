# Original ghost targeting algorithms

Original assignment: `BABY-PAC-MAN-DX-TIGHE-USE-ONLY-INCREMENTAL-NO-REUSED-UNIQUE-PROMT-ID-0013`

Continuation: `BABY-PAC-MAN-DX-TIGHE-USE-ONLY-INCREMENTAL-NO-REUSED-UNIQUE-PROMT-ID-0014`

Date: 2026-12-14 (America/New_York)

## Result

Normal Baby Pac-Man gameplay does not calculate four distinct Namco-style target
tiles. All four Bally ghosts normally steer toward the same reference coordinate at
`$6006/$6007`, which contains the player's native VDP Y/X position. Their verified
personalities are differences in axis priority, timing gates and reversal policy:

| Ghost | Normal target | Distinguishing direction policy |
|---|---|---|
| 0 | Player/reference Y/X | Three-phase Y-first, X-first, or longest-axis pattern, with an LCG/phase gate |
| 1 | Player/reference Y/X | Differently phased Y-first, X-first, or longest-axis pattern, with a different LCG gate |
| 2 | Player/reference Y/X | Third rotation of the same three policies; no LCG gate in the normal block |
| 3 | Player/reference Y/X | Fixed longest-axis, X-first, then Y-first search with explicit reverse rejection until the last fallback |

No normal targeting path reads player direction or another ghost's coordinates.
Maze location matters through the current ten-byte route record and its available
neighbor entries. `$6031` supplies timing/pseudorandom gating to ghosts 0 and 1, and
drives the shared three-state priority pattern used by ghosts 0-2.

The original engine already supports a temporary synthetic reference coordinate.
That path is guarded by the corresponding high bit in `$6012` and is outside this
normal-targeting scope, but it proves the route engine can steer toward a coordinate
other than the player without replacing movement or collision code.

## Evidence boundaries

- **Original-ROM fact:** all addresses, masks, branches and pseudocode below derive
  from the set-1 MC6809 instructions.
- **Runtime observation:** a bounded MAME 0.276 trace sampled original RAM after
  authentic coin, start and joystick inputs; it made no CPU-memory writes.
- **Disassembly conclusion:** names such as “axis priority,” “LCG,” and “reference
  coordinate” summarize demonstrated operations without assigning unproved arcade
  character identities.
- **Unresolved:** the gameplay meaning of the `$6012` special-mode bits and one
  asymmetric ghost-3 reverse test remain unassigned.

Generated C was not edited and is not treated as semantic proof.

## Shared targeting state

| Address | Verified role |
|---:|---|
| `$6006` | Reference Y used by direction selection; normally player SAT Y |
| `$6007` | Reference X used by direction selection; normally player SAT X |
| `$600A` | Current ghost X scratch |
| `$600B` | Current ghost Y scratch |
| `$600F` | Route group: 0 selects record offsets 2-5; 4 selects offsets 6-9 |
| `$6010` | Axis-priority selector consumed by `$BCBB` |
| `$6011` | Shared three-state priority pattern: `$31`, `$46`, `$88` |
| `$6031` | Per-video-IRQ LCG state |
| `$6039` | Shared gameplay phase used by setup and ghost 0/1 targeting gates |

`$A0AB-$A0B3` updates the LCG every video IRQ:

```text
lcg = (lcg * 13 + $13) & $FF
```

At `$A1AF-$A1C7`, when doubling `$6031` produces zero—that is, when its value is
`$00` or `$80`—the priority pattern advances:

```text
$31 -> $46 -> $88 -> $31
```

The three ghosts transform those bytes differently:

| `$6011` | Ghost 0: `pattern & $E0` | Ghost 1: rotate `(pattern & 3)` | Ghost 2: `(pattern & $1C) << 3` |
|---:|---:|---:|---:|
| `$31` | `$20` Y-first | `$60` X-first | `$80` longest-axis |
| `$46` | `$40` X-first | `$A0` longest-axis | `$20` Y-first |
| `$88` | `$80` longest-axis | `$20` Y-first | `$40` X-first |

Only bits 7 and 6 of `$6010` affect `$BCBB`; therefore `$60` behaves as X-first and
`$A0` as longest-axis.

## Shared direction engine

### Route-record availability

Each maze node is a ten-byte record. For route group 0, offsets 2/3/4/5 contain the
next node for X-/X+/Y-/Y+ (`$80/$40/$10/$20`). Route group 4 uses offsets 6/7/8/9
for the same directions. A zero next-node byte means that direction is unavailable.

### `$BCBB` — preferred-axis candidate

`$BCBB-$BD14` compares current ghost X/Y at `$600A/$600B` with reference X/Y at
`$6007/$6006`:

```text
if preference bit 7:
    first_axis = Y if abs(dy) >= abs(dx) else X
else if preference bit 6:
    first_axis = X, unless X already equals reference X
else:
    first_axis = Y, unless Y already equals reference Y

direction = sign of the selected delta
next_node = current_route_record[route_group + direction_offset]
return next_node, direction
```

This routine returns an unavailable candidate as `next_node=0`; its caller then
invokes `$BD15`.

### `$BD15` — fallback priority

The 16 six-byte tables at `$BF20-$BF7F` contain three `(direction, record_offset)`
pairs. Given an unavailable desired direction, `$BD15-$BDD1` tests:

1. the perpendicular direction toward the reference;
2. the opposite perpendicular direction; and
3. the reverse of the unavailable desired direction.

It returns the first nonzero next-node entry. The second eight tables are identical
direction priorities with route offsets 6-9 instead of 2-5.

### `$BDD2` — longest-axis selection with fallback

`$BDD2-$BECA` first chooses the axis with the larger absolute distance to the
reference, with Y winning a tie. If that direction is unavailable, it uses the same
target-relative fallback tables. It does not inspect the ghost's current direction.

## Ghost 0 normal algorithm

Entries `$AC18` and `$AD6A` differ only in route group 4 versus 0. Normal priority
selection is at `$AC41`/`$AD93`; direct longest-axis selection is at
`$AC5E-$AC73`/`$ADB3-$ADC4`.

```text
position = ghost0.x, ghost0.y
route_group = 4 or 0

if ghost0 special bit ($6012 & $10):
    use shared synthetic-reference path       # outside normal scope
else if ($6008 & $08):
    candidate = BDD2(longest-axis toward player/reference)
else if ($6039 <= 1 and ($6031 & $60) == 0)
     or ($6039 == 2 and ($6031 & $70) == 0):
    candidate = BDD2(longest-axis toward player/reference)
else:
    $6010 = $6011 & $E0
    candidate = BCBB($6010)
    if candidate.next_node == 0: candidate = BD15(candidate.direction)

stage candidate; commit after the ghost-0 three-observation turn filter
```

Ghost 0 does not call `$BC6F` in this normal path, so an opposite-direction result
is permitted after the turn filter.

## Ghost 1 normal algorithm

Entries `$B0E4` and `$B14C` select route groups 0 and 4. Priority calculation is at
`$B10D-$B124` and `$B177-$B18E`.

```text
position = ghost1.x, ghost1.y
route_group = 0 or 4

if ghost1 special bit ($6012 & $20):
    use shared synthetic-reference path       # outside normal scope
else if ($6008 & $04)
     or ($6039 <= 1 and ($6031 & $30) == 0):
    candidate = BDD2(longest-axis toward player/reference)
else:
    $6010 = ror3_with_initial_carry(($6011 & $03))
    candidate = BCBB($6010)
    if candidate.next_node == 0: candidate = BD15(candidate.direction)

stage candidate; commit after the ghost-1 two-observation turn filter
```

Ghost 1 uses the same target as ghost 0 but a rotated priority phase and a narrower
LCG mask. It also permits normal opposite-direction results.

## Ghost 2 normal algorithm

Entries `$B4EC` and `$B544` select route groups 0 and 4. Priority calculation is at
`$B507-$B51C` and `$B561-$B576`.

```text
position = ghost2.x, ghost2.y
route_group = 0 or 4

if ghost2 special bit ($6012 & $40):
    use shared synthetic-reference path       # outside normal scope
else if ($6008 & $02):
    candidate = BDD2(longest-axis toward player/reference)
else:
    $6010 = (($6011 & $1C) << 3) & $FF
    candidate = BCBB($6010)
    if candidate.next_node == 0: candidate = BD15(candidate.direction)

stage candidate; commit after the ghost-2 two-observation turn filter
```

Ghost 2 has the third rotation of the pattern and no `$6031/$6039` gate in its
normal block. It permits normal opposite-direction results.

## Ghost 3 normal algorithm

Entries `$B8CC` and `$B975` select route groups 0 and 4. Unlike ghosts 0-2, ghost 3
does not use `$6011`. Its normal sequence begins at `$B8E5` or `$B990`.

```text
position = ghost3.x, ghost3.y
route_group = 0 or 4

if ghost3 special bit ($6012 & $80):
    use shared synthetic-reference path       # outside normal scope
else if ($6008 & $01):
    candidate = BDD2(longest-axis toward player/reference)
else:
    for preference in [$80 longest-axis, $40 X-first, $20 Y-first]:
        candidate = BCBB(preference)
        if candidate is available and not reverse(current_direction, candidate):
            break

        candidate = BD15(candidate.direction)
        if this is the last preference:
            break                              # last fallback may reverse
        if candidate is available and not reverse(current_direction, candidate):
            break

stage candidate; commit after the ghost-3 two-observation turn filter
```

There is one verified route-group asymmetry. The route-0 X-first fallback at
`$B920-$B92A` calls `$BC6F` without first loading ghost 3's current direction into
A. The route-4 counterpart at `$B9CD-$B9DC` does load `$6021`. Whether the omitted
load is an original bug or relies on an unrecognized invariant is unresolved; the
bytes are unambiguous and were not “corrected.”

## Synthetic reference path, separated from normal play

The paths `$AC88-$AD36`, `$B002-$B0B0`, `$B40A-$B4B8`, and `$B7EA-$B898` are entered
when the actor's high `$6012` bit is set. Each performs the same algorithm using its
own fields:

```text
if at one of three hard-coded coordinate cases:
    force the associated direction and node
else:
    synthetic_reference_x = byte[$603C + $19] - $15
    synthetic_reference_y = $58
    temporarily write these to $6007/$6006

    try preference $80, rejecting reverse; use BD15 if unavailable
    if still reverse, try preference $20 and its fallback

    restore $6007/$6006 from player SAT offsets $11/$10
```

The hard-coded cases map `(X+$15,Y)` values `($A0,$4D)`, `($CA,$63)`, and
`($99,$4D)` to forced `(node,direction)` values `($3E,$10)`, `($4A,$20)`, and
`($3D,$10)`. Assigning this path a frightened or eyes-return meaning is deferred,
as required. It is not a distinct normal personality: all four copies are equivalent.

## Bounded MAME corroboration

`tools/mame/bpdx0013_target_trace.lua` records one read-only state sample per frame
after authentic coin/start and joystick input. The bounded 1,331-row run observed:

- `$6039` settled to `$01` during the sampled normal game.
- `$6011` repeated `$31 -> $46 -> $88 -> $31`.
- Every pattern transition coincided with `$6031=$00` or `$80`, as the instructions
  require; observed transition frames included 4,895, 5,028, 5,156 and 5,284.
- Ghosts 0-2 made normal opposite-direction changes: 3, 4 and 2 respectively in
  the bounded sample.
- Ghost 3 made eight direction changes and zero opposite-direction changes in the
  same sample, consistent with its stronger reverse-rejection sequence. This is
  corroboration, not proof that it can never reverse.
- `$6012` remained zero, keeping the sample in the normal path and leaving the
  synthetic-reference path unexecuted.

The trace does not prove cabinet timing or behavior.

## Can the engine support Namco-style targets?

**Evidence-supported feasibility conclusion:** yes, without replacing the entire
movement engine. The original code already demonstrates that direction selection
can consume an arbitrary native-VDP reference coordinate, and the existing maze
records supply legal neighbors, corridor movement and collision boundaries.

A future target generator could convert a Namco-style target tile into reference
X/Y and reuse `$BCBB`, `$BD15`, the maze records and all coordinate-update code.
Exact Namco behavior would still require deliberate changes to target calculation,
tie-breaking and reversal policy; the present greedy axis selector is not claimed
to reproduce Namco's intersection rules. This is a design feasibility finding, not
a gameplay implementation.

## Persistent annotations and validation

The Ghidra seed manifest now preserves:

- neutral reference-coordinate names for `$6006/$6007`;
- `$6011`, `$6031`, and `$6039` state names;
- LCG/pattern update labels at `$A0AB` and `$A1AF`; and
- normal and special targeting entry labels for all four ghosts.

`make decompile-vidiot` completed after the additions with the established stable
totals: 115 discovered functions, 115 successful exports, zero failures, 13,966
executable bytes, 812 data bytes and 17,990 unclassified bytes. The incremental run
took 16.707 seconds, including 5.154959 seconds of analysis and 4.816754 seconds of
export. No function was split and no generated C was edited.

The original archive remains unchanged at SHA-256
`e9048fce81fb549e6bf9e8d8cedc72619b1f4f48cb5ea93f4b511aa5505cfb09`.

## Unresolved behavior

- The named gameplay meaning of the high and low `$6012/$6008` modes remains outside
  normal targeting and is not inferred here.
- The intent of ghost 3's missing current-direction load at `$B925` is unresolved.
- The turn-filter delay is verified, but whether its purpose is animation timing,
  intersection stability or another design concern is not proved.
- Exact character/color identity for record 0-3 has not been assigned from targeting
  behavior alone.
- Other levels/phases may change `$6039` and therefore ghost 0/1 timing gates.

## Recommended next task

Investigate frightened and returning-eyes mode entry around the `$6012` high/low bit
transitions and execute a bounded energized collision trace. The focused goal should
be to prove which mode enters the shared synthetic-reference path and whether the
hard-coded nodes are the ghost-house return route, without yet changing gameplay.
