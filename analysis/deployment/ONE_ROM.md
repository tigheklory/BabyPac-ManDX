# One ROM consolidation: initial research

## Established facts

- One ROM's current documentation lists 27256/27C256 32 KiB emulation on supported
  28-pin Fire boards and provides a USB-capable CLI/configuration workflow.
- Baby Pac-Man's U9–U12 are four 8 KiB program ROMs covering one contiguous MC6809
  range (`$8000-$FFFF`) and share program address/data buses according to W-1283.
- U29 belongs to the separate MC6803 bus. It cannot be combined with the four video
  ROMs merely because it is on the same physical Vidiot PCB.
- A 2764 socket supplies A0–A12; a contiguous 32 KiB image additionally needs A13/A14
  and one valid output-enable/chip-select function. Those signals are not automatically
  available in any one original 24/28-pin socket arrangement.

## Engineering conclusion

A consolidated 32 KiB image is logically straightforward (`U9 || U10 || U11 || U12`),
but a safe single-device adapter is **not yet electrically specified**. Four original
chip-select outputs must never be tied together when they can actively drive opposing
levels. The adapter must decode or safely combine selection information, route A13/A14,
guarantee that only one output drives D0–D7, meet voltage/timing limits, and keep the
board reset or otherwise safe during USB programming.

## Required validation before a wiring recommendation

1. Transcribe U9–U12 pins and upstream decode gates from a high-resolution W-1283.
2. Confirm socket/jumper population and logic family on Tighe's board revision.
3. Measure inactive/active CS and OE levels and verify whether outputs are push-pull.
4. Determine A13/A14 pickup points and loading.
5. Select a specific One ROM hardware revision and confirm 2764/27256 fit, VCC routing,
   5 V compatibility, access time, reset behavior, and USB plugin/CLI support.
6. Design reversible buffered/decoded adapter logic and review contention/failure modes.
7. Bench-test without the cabinet bus, then with current limiting/logic analysis under a
   separately approved physical-hardware task.

Ordinary four-EPROM output remains the compatibility baseline. Banking or expansion is
a later design decision, not a current capability.

## Future startup selection requirement

A future One ROM design must offer startup selection among `stock`, `classic_plus`,
and `dx`. The byte-identical stock image remains independently preserved and must not
be reconstructed from either enhanced profile or hidden behind a mandatory menu patch.
Selection firmware, bank layout, input mechanism, reset behavior, and cabinet-safe
electrical design remain unimplemented.

If a selected profile eventually requires a different U29 program, startup selection
must coordinate the Vidiot bank with the matching sound-ROM selection. U29 remains a
separate MC6803 address space and electrical bus; the semantic Vidiot builder does not
presently build, bank, or select it.
