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
