# Directional ghost eyes

Tighe's request (2026-12-18), follow-up work with no prompt ID: give the ghost bodies and the
returning eyes Pac-Man-style directional eyes, using his art in
`artifacts/graphics/directional-eyes-artwork/` (`make eye-artwork`). Base build:
`namco-ai-build-04_2026-12-17_1525`. Background: `docs/design/SPRITE_PATTERN_MAP.md`.

Plan agreed with Tighe, safest first:

1. Code checks; load the art into borrowed sprite slots without displaying it.
2. Directional eyes from the current direction.
3. Pac-Man's look-ahead: decide one tile early and show the planned direction (AI change).
4. The same for the returning eyes.

## Art needed (verified from Tighe's files)

- Moving left reuses `$54`/`$58` unchanged. Right, down and up are 6 new body patterns.
- Each direction's two wiggle frames differ from the originals only in bytes 3-12 of the
  pattern, and those bytes are identical in both frames: 10 bytes per direction.
- The returning eyes differ from `$5C` in bytes 2-11 and 19-26: 18 bytes per direction. One
  direction can replace `$5C`, so 3 new patterns are needed.
- In total: 9 new patterns, built at run time from 84 bytes of art.

## Step 1 checks (done)

### Where VRAM sprite patterns come from (disassembly conclusion)

- `$9037-$9053` copies the 2,048-byte table `$F4C2` to VRAM `$3800`.
  - It masks IRQ (`ORCC #$10`) and writes through the VDP ports with direct page `$40`.
  - It unmasks and returns with `ANDCC #$EF` / `PULS D,X,Y,PC` at `$9051`.
- Its only caller is `BSR` at `$90AC`, inside the screen-clear routine `$90A5`. That routine
  copies the table and then clears the name table, and it is used by every screen change.
- The attract sequence `$82EC` also calls `$90AC` directly, after its screen routine.
- Power-up uses its own copy at `$80F0`.

### Who displays the title patterns

**Runtime observation:** about 96,000 frames of attract and automatic play. Every write of
`$D0-$E8`, `$EC`, `$F0` or `$FC` into a sprite-attribute pattern byte was traced:

| Writer | Patterns | When |
|---|---|---|
| `$A24F-$A264` via `$BC66` | `$D0`, `$D4`, `$D8` (the blue speed lines) | attract, `$602A` = `$00` |
| `$8358` (direct VDP write, every frame) | `$DC`/`$E0` animation | attract title, `$602A` = `$80` |
| `$84BB` from `$82EE` (15-byte table at `$84EB`) | `$DC`, `$E4`, `$E8` | attract title, `$602A` = `$80` |

- `$EC`, `$F0` and `$FC` were never written as pattern numbers. The `#$FC` at `$8C09` is a
  coordinate.
- After a game ends, the four ghost sprites stay in the table with their old patterns, parked
  off screen at Y = `$CF`, while attract shows the title patterns. They are not visible.

### Game in progress: `$602B` bit 7

- **Disassembly conclusion:**
  - The one-player start (`$87F6`) and the two-player start (`$880E`) set the bit.
  - Game over (`$8A73`) clears it.
  - The main loop at `$817D` sends the program to attract when it is clear.
- **Runtime observation:**
  - The RAM image was captured at each of 468 table copies, and each copy's period was
    classified by the visible sprites shown before the next copy.
  - 165 periods showed title patterns, 69 showed ghost patterns, and none showed both.
  - `$602B` bit 7 was 0 at every title copy and 1 at every ghost copy.

### Design for step 1 (proposal)

- Replace the 4 bytes at `$9051` (`ANDCC #$EF` / `PULS D,X,Y,PC`) with `JMP EYES`.
- `EYES` runs with IRQ still masked, right after the full table copy:
  - if `$602B` bit 7 is set, it writes the 9 eye patterns into VRAM slots `$EC`, `$F0` and
    `$D0-$E8`;
  - then it ends with the same `ANDCC #$EF` / `PULS D,X,Y,PC`.
- No pattern number is changed in step 1, so nothing displays the new art yet.
- When a game ends, the next screen change copies the original table back.
- Validation:
  - attract and initials are pixel-identical to the base build;
  - a replayed game matches in movement, RAM and sprite attributes;
  - VRAM differs only in the 9 slots, and only while a game is in progress.

## ROM space (open decision)

- **Needed:** 84 bytes of art, about 20 bytes of slot headers, and about 60-90 bytes of
  loader code. Roughly 170-200 bytes in all, before steps 2-4 add pattern selection.
- **Known free:** `$9FEA` (22), `$BFED` (19), `$E346-$E372` (45), and `$FC3F-$FC61` (35, inside
  slot `$F0`'s ROM bytes, which become free because slot `$F0` will be loaded from elsewhere).
  Optionally `$A1AF` (25, a now-unread update of `$6011`). About 120-145 bytes, in fragments.
- **A coverage run cannot find dead code:** the automatic player never reached maze 3, game
  over or higher levels in that run, so "never read" was not evidence of "never used".
- **Options:**
  1. **Pack the maze bitmaps** into per-maze tile dictionaries. This frees about 4.7 KiB.
     - The change affects only maze drawing, and the existing maze validator checks every
       level pixel by pixel.
     - It is the largest change, but it also covers later needs.
  2. **Merge the four identical 32-byte ghost movement blocks** (`$AC9C`, `$B016`, `$B41E`,
     `$B7FE`) and the code pairs `$A2F0`/`$A3AC`, `$A810`/`$A85C`, `$A8AB`/`$A8F7`,
     `$BF80`/`$BFB0`.
     - This frees about 100-200 bytes.
     - Each block jumps to ghost-specific targets, so the merge touches per-frame ghost code.
  3. **Do the returning eyes first** in the known free space, then the bodies after option 1
     or 2.

**Decision (Tighe, 2026-12-18): pack the mazes.**
- Done as `maze-pack-build-03_2026-12-18_1134`; see `docs/design/MAZE_PACKING.md`.
- 3,610 contiguous bytes are free at `$D176-$DF8F`, and the build is identical to
  `namco-ai-build-04` in every MAME check.
- The eye loader will be built on top of it.
