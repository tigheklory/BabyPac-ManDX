# Current verified state

Updated 2026-12-13 (America/New_York).

| Acceptance item | Actual result |
|---|---|
| Repository root | `/home/tighe/projects/BabyPac-ManDX` |
| Git initialized | Alternate persistent metadata at `.git-local`; standard `.git` blocked by read-only managed mount |
| GitHub repository/remote | Authenticated connector found no matching repo; creation unavailable and CLI unauthenticated |
| Initial commit/push | Local foundation commit created; push blocked by repository creation/authentication |
| ROM commit protection | `.gitignore` excludes original/reference/modified ROM areas and common binary/archive formats |
| Local Baby Pac-Man ROMs | Owner supplied `roms/babypac.zip`; all seven set-1 members verify in MAME |
| MAME | Native WSL MAME 0.276 verified; WSLg present |
| Original baseline | `babypac` completed a 5-second headless MAME run; no gameplay/fidelity claim |
| MC6809 assembler | LWTOOLS/LWASM 4.25 built and verified project-locally |
| MC6803 assembler | Candidate `crasm` identified; not installed because sudo is interactive |
| Ghidra | Local 12.0.4 with Temurin JDK 21.0.10 verified; MC6809 headless analysis and parallel decompilation operational |
| Python | 3.13.5 verified |
| Lua | MAME embedded Lua options verified; standalone Lua CLI absent |
| Git/GitHub CLI | Git 2.47.3; checksum-verified project-local `gh` 2.107.0, unauthenticated |
| MAME driver research | MAME 0.276 `byvid.cpp` communication implementation correlated with original ROM runtime traces |
| MPU/Vidiot protocol | Byte-latch handshake, PIA setup, `$F0/$A0` initialization, low-nibble encoding, fast command classes, and ring buffers verified for set 1 |
| Playfield event traffic | Rebounds -> `D0 A5`; energizers 2 and 3 -> identical `D1 A6 D1`; energizers 1/4 and saucers unresolved in tested state |
| Protocol tooling/evidence | Reusable MAME Lua tracer, temporary disassembly preparation, annotated excerpts, and ten bounded CSV captures committed |
| Vidiot decompilation | `make decompile-vidiot` preserves an incremental project; verified control-flow corrections produce 111/111 C exports with zero failures and unchanged byte coverage |
| Automated code/data discovery | Heuristic Code Finder compiled but was rejected after an isolated run selected the wrong platform, added verified data false positives and failed on 16-bit address overflow; persistent project unchanged |
| Hardware/One ROM | Initial evidence documents created; physical communication polarity/timing still needs cabinet measurement |
| Gameplay specification | Preserved in `GAME_DESIGN.md`; no gameplay implementation started |
| Prompt ledger | Tighe-supplied assignments 0000, 0001 and 0007 through 0010 recorded; intervening IDs were not inferred |

## Material blockers

1. The `babypac2` U9 image is absent; set-2 comparison remains blocked. Set-1 ROMs
   now permit baseline, disassembly, rebuild, and protocol work.
2. Tighe must authenticate GitHub CLI before private repository creation and push.
3. The managed empty `.git` mount must be absent before `.git-local` can be renamed
   to a normal `.git` directory.
4. Installing `crasm` and optionally standalone Lua still requires Tighe to run the
   documented sudo command or provide another writable tool path. Vidiot Ghidra work
   is no longer blocked.
5. One ROM consolidation needs high-resolution schematic net transcription and
   physical-board verification before any adapter wiring can be recommended.
6. Original-game prerequisites for energizers 1/4, left/right saucers, and a
   reproducible pinball-to-video return have not been established.
7. Physical cabinet polarity and handshake timing have not yet been captured; MAME
   runtime verification does not establish cabinet compatibility.

## Not done

No ROM was modified, no gameplay correctness was claimed, no physical hardware was
touched, no protocol value was invented, no virtual MPU was implemented, and no
gameplay feature was implemented.
