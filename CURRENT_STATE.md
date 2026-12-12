# Current verified state

Updated 2026-12-12 (America/New_York).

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
| Ghidra | 12.2 requirements researched; built-in 6809 language verified in source, MC6803 support not established; Java/Ghidra absent |
| Python | 3.13.5 verified |
| Lua | MAME embedded Lua options verified; standalone Lua CLI absent |
| Git/GitHub CLI | Git 2.47.3; checksum-verified project-local `gh` 2.107.0, unauthenticated |
| MAME driver research | Current `byvid.cpp` and `ballysound.cpp` inspected at pinned MAME master commit |
| Hardware/protocol/One ROM | Initial evidence documents created; event-byte decoding remains unknown |
| Gameplay specification | Preserved in `GAME_DESIGN.md`; no gameplay implementation started |
| Prompt ledger | Initialized with assignment 0000 |

## Material blockers

1. The `babypac2` U9 image is absent; set-2 comparison remains blocked. Set-1 ROMs
   now permit baseline, disassembly, rebuild, and protocol work.
2. Tighe must authenticate GitHub CLI before private repository creation and push.
3. The managed empty `.git` mount must be absent before `.git-local` can be renamed
   to a normal `.git` directory.
4. Installing Java 25, Ghidra 12.2, `crasm`, and optionally standalone Lua requires
   Tighe to run the documented sudo command or provide another writable tool path.
5. One ROM consolidation needs high-resolution schematic net transcription and
   physical-board verification before any adapter wiring can be recommended.

## Not done

No ROM was modified, no gameplay correctness was claimed, no physical hardware was
touched, no protocol value was invented, and no gameplay feature was implemented.
