# 27C256 EPROMs for more Vidiot program space: schematic reading

Date: 2026-12-17. Source: Vidiot schematic W-1283 rev. C in the Bally Baby Pac-Man manual
(`docs/REFERENCES.md`), read from the scanned drawing. Labels follow `AGENTS.md`. Nothing here
has been measured on Tighe's board; the drawing shows jumper options (E-pads), and which ones
are fitted on his board is not known.

## What the schematic shows

- **CPU and decode (schematic reading):** U8 MC6809. U15 74LS155 address decoder (jumpers
  E8-E17 select which of A11-A15 feed it) splits the 64 KiB space into 8 KiB blocks. Together
  with the modeled map in `docs/design/0007_AUTOMATED_VIDIOT_DECOMPILATION.md`, every block is
  in use: MPU latch `$0000`, PIA `$2000`, TMS9928A `$4000`, RAM `$6000` (aliased to `$7FFF`),
  and the four ROM sockets U9-U12 at `$8000-$FFFF`.
- **RAM (schematic reading):** U13 and U14 are MCM2114 (1K × 4 each), so 1 KiB, matching the
  runtime use of `$6000-$63FF`.
- **ROM sockets (schematic reading):** 28-pin, drawn for 2716/2732/2764 with jumpers.
  - Pin 1 (Vpp): +5 V.
  - Pin 2 (A12 on a 2764): U9 has jumpers E1-E4 choosing A12 or A13; U10-U12 take a common net.
  - Pin 26 (NC on a 2764, A13 on a 27256): tied to +5 V on U9, U10 and U11.
  - Pin 27 (/PGM on a 2764, A14 on a 27256): U9-U11 go to a common net marked "27" whose
    source was not traced; U12 has jumpers E18/E19/E25 (+5 V or ground).
  - Pin 20 (/CE) and pin 23 have further jumper options (E20-E24, E26, E42-E50).
- **PIA U7 (schematic reading, low confidence):** PA0-PA7 and PB0-PB7 are all used. CB1/CB2
  may be unconnected; this needs a closer look and a board check.

## Conclusions

- **Disassembly/schematic conclusion:** the CPU has no free address space for more ROM. Each
  socket decodes only 8 KiB, so a 27C256 adds nothing unless something drives its A13/A14
  (pins 26/27) during play: bank switching.
- **Drop-in use (proposal):** a 27C256 works in place of a 27C64 if the 8 KiB image is written
  four times, so the levels on pins 26/27 do not matter. Pin 1 at +5 V is a valid read state.
- **Banking hardware (proposal, not designed):** a small latch that captures a write to a
  reserved address and drives pins 26/27 of the banked sockets. Candidate address: the RAM
  alias range `$6400-$7FFF`, where a write also lands harmlessly in one reserved RAM byte. It
  needs A10-A15, R/W, E and D0-D1 (or more) from the board. **Pins 26 (and possibly 27) are
  hard-wired to +5 V, so they must be isolated, for example with an adapter socket that does
  not insert those pins, before anything drives them.** Never connect a driven output to them
  in place.
- **Layout (proposal):** keep U12 (`$E000-$FFFF`: vectors, interrupt code, bank switching
  code) fixed and bank U9-U11. With two bank lines that is 3 × 32 KiB + 8 KiB = 104 KiB.

## Before any wiring

1. Measure pins 1, 2, 20, 22, 23, 26 and 27 of U9-U12 on Tighe's board and record which E-pads
   are fitted.
2. Trace the "27" net and the decode inputs on a higher-resolution scan or the board.
3. Prototype banking in MAME before any hardware.
4. Compare with One ROM address-hotspot banking (`ONE_ROM.md`), which would need no wires.
