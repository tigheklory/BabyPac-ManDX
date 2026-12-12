# Virtual MPU implementation plan

## Recommended sequence

Use MAME in three progressively stronger modes while keeping the production Vidiot ROM
unchanged.

1. **Original MPU reference mode:** current `babypac` driver plus scripted switch input.
   Lua/debugger taps observe the genuine MPU and Vidiot transaction path.
2. **Scripted virtual MPU mode:** a narrowly scoped development-only MAME configuration
   replaces the MPU-side producer but drives the same data latch, enable, and status
   lines with verified timing. Scenario files emit only decoded protocol events.
3. **Interactive mode:** a local browser UI talks to the scripted harness through a
   localhost bridge, displaying raw bytes, decoded events, handshake state, and history.

## Why Lua first but not exclusively

MAME Lua exposes address-space read/write taps, debugger control, input ports, and
frame callbacks. That is sufficient for trace capture, reproducible physical-switch
scenarios through the original MPU, and early protocol analysis. The current driver's
private latch variables and PIA input lines are not a stable public Lua device API.
Therefore direct virtual-MPU control will probably require a small development driver
extension or a dedicated emulated interface device rather than patching MC6809 RAM.

## Required properties

- Preserve data inversion, latch enable, status direction, edge ordering, pulse widths,
  timeout behavior, reset state, and transaction pacing established by evidence.
- Never write Vidiot gameplay variables or add development commands to production ROMs.
- Log raw and decoded views; unknown values remain unknown.
- Scenario schema includes protocol version, timing, preconditions, actions, and expected
  transport acknowledgements without claiming gameplay correctness.
- Browser controls for four energizers and two saucers appear only after their independent
  encodings are verified.

## First deliverable after ROM acquisition

A headless trace that starts the unmodified set, injects one verified playfield switch
through MAME's input system, and records all MPU/PIA/MC6809 communication accesses. It
should be compared with an idle trace and repeated deterministically before any decoder
or browser panel is written.
