# Initial hardware baseline

## Evidence status

`Verified` below means directly supported by the Bally schematic/manual and/or a
specific current MAME implementation entry. It does not mean physically measured on
Tighe's board. `To verify` items require schematic zoom, ROM analysis, or measurement.

## Verified configuration

- Bally MPU uses an MC6800-family CPU; MAME models its oscillator input as
  3.579545 MHz divided by four, approximately 894.886 kHz.
- Vidiot U8 is an MC6809. MAME supplies a 3.579545 MHz crystal clock. The MC6809's
  internal divide-by-four makes the E/Q bus-cycle rate approximately 894.886 kHz;
  instruction throughput varies by instruction. Physical clock measurement remains due.
- U9/U10/U11/U12 are four 8 KiB video program ROMs spanning MC6809 `$8000-$FFFF`.
- U13/U14 are MCM2114 static RAM devices. The schematic population implies 2 KiB;
  current MAME maps `$6000-$63FF` mirrored through `$7FFF`, effectively a 1 KiB window.
  Resolve this discrepancy before depending on the upper physical capacity.
- U15 is the TMS9928A VDP. MAME clocks it at 10.738635 MHz, configures 16 KiB VRAM,
  and connects its interrupt output to MC6809 IRQ.
- MC6809 VDP accesses are decoded at `$4000`/`$4001`, mirrored through `$4FFF` in MAME.
- The display is rotated 90 degrees in MAME. Native TMS raster logic is therefore
  displayed in portrait; native scanline sprite limits appear as portrait vertical strips.
- Vidiot U7 is MC6821 PIA at `$2000-$2003`, mirrored through `$2FFF` in MAME, with
  interrupt output connected to MC6809 FIRQ in the model.
- U27 is the MC6803 sound CPU; MAME supplies 3.579545 MHz and models U29 as an 8 KiB
  ROM at `$C000-$DFFF`, mirrored at `$E000-$FFFF` (the generic Cheap Squeak map also
  has a lower ROM window for configurations that populate it).
- MC6803 port 1 drives the 8-bit ZN429E-compatible DAC in MAME. Port 2 receives the
  four-bit sound selection and interrupt state and returns an acknowledge bit.
- The physical Vidiot schematic includes a reset/power section and separate +5V/+5VA,
  unregulated 12V, analog video, and audio domains. No physical changes are authorized.

## ROM sockets and MAME address ranges

| Socket | Device | Size | CPU range/model |
|---|---|---:|---|
| MPU U2 | 2732-class | 4 KiB | MPU mirrored decode; see manifest |
| MPU U6 | 2732-class | 4 KiB | MPU mirrored decode; reset vectors reside in mapped high range |
| Vidiot U9 | 2764-class | 8 KiB | MC6809 `$8000-$9FFF` |
| Vidiot U10 | 2764-class | 8 KiB | MC6809 `$A000-$BFFF` |
| Vidiot U11 | 2764-class | 8 KiB | MC6809 `$C000-$DFFF` |
| Vidiot U12 | 2764-class | 8 KiB | MC6809 `$E000-$FFFF` |
| Vidiot U29 | 2764-class | 8 KiB | MC6803 `$C000-$DFFF`, mirror `$E000-$FFFF` in MAME |

## To verify before hardware design

- Exact U9–U12 chip-select equations, polarity, output-enable routing, and address-line
  fanout from a high-resolution W-1283 transcription.
- Actual RAM population/decoding and all mirrors on Tighe's Vidiot revision.
- Reset timing, bus electrical levels, EPROM access-time requirements, and socket/jumper
  configuration on the physical board.
- Whether MAME's duplicate PIA IRQ-A hookup is an implementation typo and what the
  actual U7 IRQA/IRQB schematic wiring does.
- Physical video/sound clock values and timing-sensitive VDP behavior.
