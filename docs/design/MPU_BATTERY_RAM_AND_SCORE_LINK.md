# MPU battery RAM use and how the score crosses the link (2026-12-30)

**Questions (Tighe, 2026-12-30):** "How does Baby Pac-Man send the score and other information
back and forth between the MPU and Vidiot boards? How much of the saved RAM does the MPU use? Is
there still space to save the vidiot settings if we found a way?"

Earlier protocol work: `docs/design/0001_MPU_VIDIOT_PROTOCOL.md` (link mechanics, command classes).

## The link

Verified fact / disassembly conclusion (0001): one byte at a time through a latch, each byte
acknowledged with two status bits. The MPU holds one pending byte per direction (`$0051`,
`$0052`). The Vidiot buffers both directions in 128-byte rings (`$6130` in, `$61B0` out). Classes:
`$D0-$D3` from the MPU increment Vidiot counters `$604A-$604D`; `$A0-$BF` from the MPU select
sounds; other MPU bytes go into the Vidiot's incoming ring; `$B0-$B5` from the Vidiot increment
MPU counters `$000E-$0013`; `$A4-$A7` from the Vidiot clear one bit each of battery cell `$0248`.

## Score during maze play

Runtime observation (MAME 0.276, original set-1 ROMs, auto-player, 5,000 frames, read-only taps
on the Vidiot's latch window `$0000-$1FFF`):
- Every dot: the Vidiot sends `$B1`, and the MPU answers `$D1` one frame later
  (e.g. frames 1339/1340, 1345/1346, ... about every 7-8 frames while Baby eats dots).
- An energizer: `$B1` four or five times in a row and `$A5` (a sound).
- In the whole run: Vidiot to MPU `$B1` x80, `$B2` x4, `$B6` x2; MPU to Vidiot `$D1` x335,
  `$D2` x93 (the extra `$D1`/`$D2` came during pinball play).

Hypothesis (consistent with the above and with 0001's handler addresses, not yet proven by
disassembly): the **MPU keeps the real score**. The Vidiot reports scoring events as `$B0-$B5`
(one per unit of a score digit; a dot, 10 points, is `$B1`), the MPU adds them to its own score,
and it sends `$D0-$D3` back, with which the Vidiot advances the copy it shows on the screen.
Pinball scoring reaches the Vidiot the same way (`$D1`/`$D2` without a `$B1` first).

## MPU battery RAM

Verified in MAME's driver (`src/mame/pinball/byvid.cpp`, `by133_state::main_map`; MAME is an
implementation, not proof of the board): `map(0x0200, 0x03ff).ram().share("nvram"); // 256x4 in
5101L U8 MPU, battery backed (D4-7 are data, A4-8 are address)`. The board's chip is a 5101L,
256 x 4 bits (128 bytes' worth); only data bits D4-D7 exist. MAME stores it as 512 bytes. The
Vidiot's RAM (`$6000-$63FF`) is not battery-backed in the driver, matching the observed power-on
reset of DX settings.

Runtime observation (MAME, read-only taps on the MPU's `$0200-$03FF`):
- At power-up one MPU routine (`$5A35`/`$5A5B`) reads and writes every address `$0200-$031C`;
  the high scores survive, so it is a non-destructive check (hypothesis: a RAM test).
  Nothing above `$031C` is ever touched.
- After power-up, in 40,000 frames of attract mode and auto-played games: 202 of the 256 cells
  in `$0200-$02FF` were used (95 written, 185 read). Written: `$0200-$021C`, `$0221-$024B`,
  `$028E-$029B`, `$02A3-$02A9`, `$02B1-$02B2`. Read only: `$0256-$028D`, `$029C`, `$02AA`, and
  eight groups of six, `$02C7-$02CD` ... `$02F9-$02FE` (hypothesis: the TOP EIGHT score table).
- Not touched after power-up: 54 cells, `$021D-$0220`, `$024C-$0255`, `$029D-$02A2`,
  `$02AB-$02B0`, `$02B3-$02C6`, `$02CE`, `$02D5`, `$02DC`, `$02E3`, `$02EA`, `$02F1`, `$02F8`,
  `$02FF`. **This does not prove they are unused**: audits, adjustments or rare events not seen
  in the run may use them, and the power-up check reads everything, so values read only at
  power-up cannot be told apart. Only a disassembly of the MPU's references settles it.

## Saving the DX settings: assessment

- Space: the three settings need 3 bits, one 4-bit cell. If any one cell is truly free, there is
  room. Unresolved until the MPU code is disassembled.
- Path (the real obstacle): the MPU ROM is not changed (AGENTS.md), so the Vidiot can only use
  existing commands. No known command stores an arbitrary Vidiot value in battery RAM and sends
  it back after power-on. `$A4-$A7` can only clear bits of `$0248` (hypothesis: the four
  energizer lamps; reset by the MPU during play), so they are not a store.
- Candidates to research (proposals): (1) data the MPU already keeps for the Vidiot and sends
  back, such as the high-score table and initials, if any part of it is never shown; (2) MPU DIP
  switches or adjustments, if the MPU passes some of them to the Vidiot (e.g. in the start
  sequence `F1 F9 05 B1 F8 FB F3 C6 C5 CB`, whose bytes are not yet decoded).
