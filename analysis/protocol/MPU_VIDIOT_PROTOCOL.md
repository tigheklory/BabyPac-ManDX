# MPU/Vidiot protocol research index

The verified Prompt 0001 investigation is documented in
`docs/design/0001_MPU_VIDIOT_PROTOCOL.md`. It supersedes the initial unknown-state
notes below and adds annotated ROM excerpts, reproducible MAME instrumentation, CSV
captures, a command table, and a handshake state machine.

## Verified Prompt 0001 summary

- Startup is a logical MPU `$F0` request and Vidiot `$A0` reply.
- MPU RAM `$0051` and `$0052` are one-byte pending/received slots using `$FF` as the
  empty sentinel. Vidiot rings at runtime `$6130` and `$61B0` buffer each direction.
- The MPU complements an outgoing logical byte's low nibble at `$58CB-$58D4`; MAME
  0.276 reverses that port polarity with `XOR $0F` before the Vidiot reads it.
- Rebounds produced logical `D0 A5`. Energizers 2 and 3 both produced `D1 A6 D1`.
- Energizers 1/4 and the left/right saucers produced no event-correlated transaction
  under the recorded state and timing. This is bounded negative evidence, not a
  claim that they never communicate.
- Return from pinball to video was not reproducibly established.

See `analysis/protocol/captures/0001/README.md` for the machine-readable evidence.

# Historical initial findings

## Verified transport behavior in current MAME

MAME models two byte latches plus status/handshake lines; the semantic command values
are not yet decoded.

- MPU-to-video: when MPU U11 port A bit 2 is low, a write to MPU U10 port A stores
  `data XOR $0F` in the byte read by the MC6809 at `$0000-$1FFF`.
- Video-to-MPU: an MC6809 write at `$0000-$1FFF` stores the byte returned by MPU U10
  port B when MPU U11 port A bit 1 is low.
- MPU U11 port A bits 1 and 2 drive Vidiot PIA U7 CA1 and CA2 in MAME.
- When MPU U11 port A bit 3 is low, MPU U10 port B returns the inverted low two bits
  of Vidiot U7 port A. These appear to be status/handshake information.
- Vidiot U7 CB2 drives the sound interrupt path and an indicator in MAME; U7 port B's
  low five bits select sound. This is distinct from the inter-board data latch.
- The physical schematic labels communication signals including Enable Output Data,
  Video Output Data, Video Input Data, Latch Input Data, Enable Status Data, and
  Status Data, implemented around U1/U2 74LS374 devices and logic.

These are transport observations, not decoded gameplay commands. MAME's code also
contains simplifications and unresolved comments, so schematic and ROM traces must
corroborate them.

## Known switch-side evidence

Current MAME maps four distinct playfield switches to energizer 1–4 and maps separate
left/right maze saucer switches. This proves the emulated MPU can observe distinct
physical switch identities. It does **not** yet prove that the original MPU sends all
four energizer states or saucer identity distinctly to the Vidiot.

## Unknown semantic fields

Every requested gameplay event remains undecoded: startup, credits/start, player/ball,
energizers, fruit, tunnel speed, saucer identity, drain/retention/release, video entry,
score, lives, game over, and sound requests. No command byte or bit assignment is
accepted until supported by both ROM analysis and observed bus/PIA traces.

## Next evidence procedure

1. Obtain and hash both original MPU/video revisions.
2. Produce annotated control-flow and cross-reference maps around `$0000` I/O and U7.
3. Add MAME Lua/debugger taps to both CPUs' PIA and communication address ranges,
   recording timestamp, CPU, PC, address, read/write, data, and relevant PIA state.
4. Exercise one physical switch event at a time through the original MPU emulation.
5. Compare repeated traces, infer a candidate transaction state machine, then falsify it
   with timing variations and multi-event scenarios.
6. Confirm important conclusions on the cabinet with non-invasive observation before
   designing production behavior.

## Appended 2026-12-17: physical observation by Tighe

On his cabinet, the video side shows each energizer and each saucer separately, and what it
shows matches the one activated on the playfield. So energizer identity (1-4) and saucer
identity (left/right) do reach the Vidiot. This supersedes the "no event-correlated
transaction" negative evidence above for the question of whether identity is sent. Which bytes
or bits carry it is still not decoded.
