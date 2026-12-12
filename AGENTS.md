# Enduring engineering policy

## Mission and hardware boundary

- Target original Baby Pac-Man hardware with replacement ROMs.
- Preserve the Bally MPU, Vidiot, MC6809, TMS9928A, MC6803, CRT, controls,
  playfield, switches, lamps, solenoids, saucers, and original inter-board protocol.
- Keep the original MPU responsible for physical hardware. Do not modify MPU ROMs
  unless a desired behavior is conclusively impossible through the verified protocol.
- Do not add production-only hooks for development convenience.

## Evidence

- Treat original ROMs, Bally schematics/manuals, and observed physical behavior as
  primary authorities. Use current MAME code as an inspectable implementation, not
  proof that physical behavior is identical.
- Label statements as verified fact, runtime observation, disassembly conclusion,
  hypothesis, proposal, or unresolved question.
- Do not invent protocol bytes, pin assignments, memory behavior, graphics, or test
  results. Automated tests never supersede Tighe's physical gameplay testing.
- Preserve unrelated work. Add independently named research when changing another
  contributor's document would erase provenance.

## ROM and asset handling

- Never commit original ROMs, complete modified ROMs, proprietary extracted assets,
  credentials, machine-specific paths, Ghidra databases, or bulky emulator output.
- Preserve owner-supplied originals byte-for-byte. Build into numbered, immutable
  output directories and record input/output hashes.
- Distribute authored source and patches, not copyrighted complete images.
- Original graphics references must come from verified ROM/VRAM data. Do not use
  approximations or generated art as a substitute.

## Development process

- Prefer small, reversible, evidence-backed changes. Do not perform speculative
  rewrites or implement long-term gameplay before prerequisites are understood.
- Preserve portrait rotation when reasoning about TMS9928A geometry. The native
  four-sprites-per-scanline rule maps to vertical strips on the installed display.
- A virtual MPU must drive the authentic Vidiot interface and handshake. It must not
  patch Vidiot variables or require production-ROM hooks.
- Never connect actively driven chip-select outputs together. One ROM wiring remains
  experimental until schematic nets, logic polarity, timing, and voltage behavior
  are verified on the relevant hardware revision.

## Project bookkeeping

- Sequential ROM build numbers and project prompt IDs are independent.
- Prompt IDs are allocated only by Tighe. The ledger is append-only; never reuse an ID.
- Append meaningful work and actual results to `AGENTS_LOG.md`.
