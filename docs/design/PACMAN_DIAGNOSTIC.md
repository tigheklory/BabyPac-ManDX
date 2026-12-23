# Pac-Man diagnostic ROMs (side project)

Tighe, 2026-12-23: "My Pac-Man arcade cabinet is glitching out like this, as a side sub
project in this project I want to make a pac-man diagnostic ROM ... I want to be able to
figure out the problem by swapping some ROMs." This is for his Pac-Man board, not Baby Pac-Man.

## The fault in the photos

**Method:** MAME's `pacman` set (assembled in scratch storage from Tighe's `pacman` and `puckman`
zips) was run through attract mode, and video and color RAM were saved every 30 frames. A tile
renderer was checked against MAME's screen: 0 differing pixels. The saved screens were then
re-drawn under single-fault models: each tile-code bit stuck at 0 or 1, each video address bit
stuck, and each tile-ROM row or half address line stuck. Pictures are in ignored
`artifacts/pacman-diag/evidence/`.

**Best match (simulation compared by eye with Tighe's photos):** the low four bits of
every tile code read as 0 by the time they reach the tile ROM. That model reproduces:
- "10 PTS" as "00 PPP" (`$31`→`$30`; `$5D-$5F`→`$50`);
- "© 1980" as "P 0000";
- the two blue double lines across the nickname screen (chase-track tile `$FC`→`$F0`);
- the wavy maze walls (`$C0-$FF` collapse to four shapes);
- dots that still look right (`$10` is unchanged).

No single stuck bit matched. Sprites look right in the photos, which fits, because they come
from another ROM (5F).

**Hypothesis:** one part carrying tile code bits 0-3 from video RAM to the tile ROM's
address inputs A4-A7 (for example, half of a latch or buffer) is failing, or 5E itself or its
socket. The schematic has not been checked, so no part is named.

## Tile-ID ROM

`tools/pacman_diag/make_tile_id_rom.py` writes a tile ROM in which every tile shows its own code
in hex, drawn in that file (no original art). Builds go to ignored `artifacts/pacman-diag/`:
`pacman.5e` for one 2732, and the two 2716 halves for Namco-style 5E + 5H. MAME check (runtime
observation): with it in 5E, `pacman` shows every tile's code upright, for example
`3B 53 48 41 44 4F 57` for "-SHADOW".

How to read it on the board:
- every code ends in 0: the fault is upstream of 5E. Probe 5E's A4-A7.
- codes look right: the path is fine and the original 5E chip or its socket is the suspect.
- right codes in the wrong places: the video RAM address path.

Not tested on Tighe's board yet.

## Community repair guide (https://lawnmowerman.rotheblog.com/, read 2026-12-23)

Secondary source (community guide, not a schematic). The 2114 RAMs are at 4K-4R: "4K (low bits),
4N (high bits) are Character Data $4000 - $43FF"; 4L/4P are color, 4M/4R scratch. The guide has no
entry for this exact symptom; the nearest are 1H (74LS174, maze corruption via a chip-select path)
and 4D pin 2 (corrupts sprites too, which does not fit here).

**Hypothesis:** the fault model (tile code bits 0-3 read as 0) is exactly 4K's half of character
RAM, so 4K or its socket or output path is the first suspect. Suggested test: swap 4K with 4L. If
the tiles become right and colors go wrong, the 4K chip is bad; if nothing changes, probe 4K's data
pins (2114 pins 11-14) and 5E A4-A7 (pins 4, 3, 2, 1).

## Board locations (Midway assembly drawing, read 2026-12-23)

Primary source: Midway "Pac-Man Parts and Operating Manual" (Dec 1980), page 33, Assembly Drawing
A082-91375-A000 (archive.org item `ArcadeGameManualMidwaysPac-manPartsAndOperating`). The drawing
is not committed; a marked copy is in ignored `artifacts/pacman-diag/evidence/`.

Verified from the drawing: column 4 holds six 2114-2 RAMs at 4R, 4P, 4N, 4M, 4L, 4K (top to
bottom as drawn); 4K is the lowest, just above row J. 5E and 5F are 24-pin "E" and "F" 2532 sockets;
4D is a 74LS273. The manual's RAM test table lists "Bad V Ram-0 4K".

**Hypothesis (revises the 4K-first ranking):** if the board passes its power-up RAM test, the CPU
reads 4K correctly, so the chip itself is less likely and the fault is more likely on the video
read path between the RAM and 5E (for example the 74LS273 at 4D, which the guide's 2732 retrofit
note connects to 5E). Not yet checked against the schematic.
