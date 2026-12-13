# Baby Pac-Man original MPU/Vidiot protocol

Prompt: `BABY-PAC-MAN-DX-TIGHE-USE-ONLY-INCREMENTAL-NO-REUSED-UNIQUE-PROMT-ID-0001`

Date: 2026-12-12 (America/New_York)

## Result

The original link is a bidirectional, one-byte-at-a-time latch protocol with two
status bits and explicit acknowledge transitions. The MPU firmware holds one pending
byte per direction at RAM `$0051` and `$0052`; the Vidiot decouples the physical
latches from gameplay with two 128-byte rings at runtime addresses `$6130` and
`$61B0` (`U=$6000`). Startup is a verified logical `$F0` request / `$A0` reply
exchange.

The MPU stores logical outgoing commands, complements their low nibble immediately
before writing U10 port A, and MAME applies the inverse `XOR $0F` when representing
the byte seen by the Vidiot. Thus `$DF` on the emulated MPU port is logical `$D0`,
and `$A9` is logical `$A6`. The XOR is transport polarity, not a semantic command
transformation.

Controlled runtime tests establish only the following playfield-event results:

- Rebounds, used here to enter pinball motion, immediately produced logical `D0 A5`.
- Energizer 2 and energizer 3 each produced the identical logical sequence
  `D1 A6 D1`. The Vidiot therefore cannot distinguish those two events from these
  transactions alone.
- Energizer 1, energizer 4, left saucer, and right saucer produced no transaction
  correlated to their isolated five-frame input pulse in the tested state.
- Exercising energizers 2, 3, 1, and 4 before either saucer did not establish the
  missing saucer prerequisite. Return from pinball to video was not reproducibly
  reached, so saucer identity and return behavior remain unresolved.

The negative results are bounded to the tested original-game state. They do not prove
that those switches are never communicated after other prerequisites.

## Evidence boundaries

| Evidence class | Source | What it establishes |
|---|---|---|
| Original ROM | Set-1 MPU and Vidiot images, hash-verified before extraction | Instructions, constants, RAM use, dispatch and handshake logic |
| Schematic | Bally service manual, Vidiot W-1283 revision C, communication interface | Physical latches, buffers/inverters, status and enable signal topology |
| MAME implementation | MAME 0.276 `src/mame/pinball/byvid.cpp` | How this emulator represents the latches, status selection, CA1/CA2 and `XOR $0F` |
| Runtime observation | MAME 0.276 Lua address taps plus authentic input-field transitions | Bytes and handshakes actually executed by the original ROMs in each recorded scenario |
| Unverified | Physical cabinet electrical capture and unestablished game-state prerequisites | Real-board timing/polarity margins and unobserved event meanings |

MAME observations do not establish physical-cabinet compatibility.

## Reproducibility and ROM preservation

The read-only input was `roms/babypac.zip`. Its SHA-256 before and after this
investigation is:

```text
e9048fce81fb549e6bf9e8d8cedc72619b1f4f48cb5ea93f4b511aa5505cfb09
```

All seven member hashes are checked by
`tools/analysis/prepare_protocol_disassembly.py` before any derived file is written.
The script defaults to `/tmp/bpdx-0001-disassembly`; no original or combined ROM image
is written to the repository. The existing canonical member hashes remain in
`docs/design/ROM_BASELINE_VERIFICATION.md`.

Disassembly used F9DASM 1.83 built from official source commit
`ba842910cab9b343cb299fe74380950f22f04b70`. Java and Ghidra were unavailable, but
that did not block instruction-accurate MC6800/MC6809 work. The reproducible sequence
is:

```bash
project_root=$PWD
python3 tools/analysis/prepare_protocol_disassembly.py \
  --output /tmp/bpdx-0001-disassembly

cd /tmp/bpdx-0001-disassembly
"$project_root/.tools/f9dasm-ba842910/bin/f9dasm" -6800 -offset 5000 \
  -info "$project_root/disassembly/mpu/babypac_set1_protocol.info" \
  -out mpu.asm mpu_u2_upper.bin

"$project_root/.tools/f9dasm-ba842910/bin/f9dasm" -offset 8000 \
  -info "$project_root/disassembly/vidiot/babypac_set1_protocol.info" \
  -out vidiot.asm video_8000.bin
```

Full generated disassemblies remain temporary. The repository contains only the
small, annotated communication excerpts:

- `disassembly/mpu/0001_protocol_routines.asm`
- `disassembly/vidiot/0001_protocol_routines.asm`

## Physical communication path

The W-1283 revision C schematic's communication interface shows U1/U2 74LS374
latches, U3/U4 inverter/buffer stages on video input data, U6 status logic, and the
named control paths for latch input data, enable output data, enable status data,
video input data, video output data, and status data. This corroborates a parallel
byte-latch link with separately selected data and status paths.

The verified logical path is:

```text
MPU $0051 -> low-nibble polarity transform -> U10 port A / latch
           -> Vidiot $0000-$1FFF read -> Vidiot incoming ring $6130

Vidiot outgoing ring $61B0 -> Vidiot $0000-$1FFF write / latch
           -> U10 port B selected read -> MPU $0052

Vidiot U7 port A bits 0-1 -> status path -> MPU U10 port B low bits
MPU U11 port A bits 1-2 -> Vidiot U7 CA1/CA2 acknowledge/control
```

The schematic and firmware establish that interface polarity is material. A complete
bit-by-bit transcription of every high-nibble path across both board sheets and the
harness is still required before claiming the exact electrical reason only the low
nibble is compensated in MPU software and MAME.

## MAME 0.276 representation

MAME's implementation is useful corroboration, not hardware authority:

- `u10_a_w`: while MPU U11 A bit 2 is low, stores `data ^ 0x0f` in
  `m_mpu_to_vid`.
- `sound_data_r`: exposes `m_mpu_to_vid` to Vidiot reads over `$0000-$1FFF`.
- `sound_data_w`: stores a Vidiot write over that window in `m_vid_to_mpu`.
- `u10_b_r`: when U11 A bit 1 is low, returns `m_vid_to_mpu`; when bit 3 is
  low, returns `~m_u7a & 0x03` as status.
- `u11_a_w`: drives Vidiot U7 CA1 from bit 1 and CA2 from bit 2.
- Vidiot U7 interrupts assert the MC6809 FIRQ input. MPU U10 A/B interrupt outputs
  assert the M6800 IRQ input.

The MPU ROM transform at `$58CB-$58D4` is the inverse of MAME's transformation:

```text
port_byte = (logical_byte & $F0) | ((~logical_byte) & $0F)
vidiot_byte_in_MAME = port_byte XOR $0F = logical_byte
```

There is no corresponding semantic XOR in the Vidiot receive routine; it reads the
logical value directly at `$A15F`.

## PIA configuration

These are the complete protocol-relevant settings made after ROM diagnostics. Raw
control bytes are included to avoid inventing undocumented signal semantics.

| Board / PIA | Register | Init value | Protocol role | ROM address |
|---|---:|---:|---|---:|
| MPU U10 | DDRA `$0088` | `$FF` | Shared output; outgoing communication byte when selected | `$5B00` |
| MPU U10 | CRA `$0089` | `$35` | Port selected; CA1 interrupt enabled | `$5B0F` |
| MPU U10 | DDRB `$008A` | `$00` | Input for switches, Vidiot data, or Vidiot status | `$5B07` |
| MPU U10 | CRB `$008B` | `$35` | Port selected; CB1 interrupt enabled | `$5B11` |
| MPU U11 | DDRA `$0090` | `$FF` | Output select/handshake byte | `$5B02` |
| MPU U11 | CRA `$0091` | `$34` | Port selected | `$5B17` |
| MPU U11 | DDRB `$0092` | `$FF` | Output; other MPU duties, not link data | `$5B04` |
| MPU U11 | CRB `$0093` | `$34` | Port selected | `$5B0B` |
| Vidiot U7 | DDRA `$2000` | `$FF` | Output status bits; shadow initialized to `$03` | `$8098`, `$80AD` |
| Vidiot U7 | CRA `$2001` | `$1F` | Port selected; CA input interrupt configuration | `$80A3` |
| Vidiot U7 | DDRB `$2002` | `$FF` | Output to sound-selection path | `$809E` |
| Vidiot U7 | CRB `$2003` | `$34` | Port B selected | `$80A8` |

During each MPU service pass, U11 port A selects one of three paths:

| U11 A write | Selected operation | MPU ROM |
|---:|---|---:|
| `$F7` | Bit 3 low: read inverted Vidiot U7 status bits through U10 B | `$58C3-$58D7` |
| `$FB` | Bit 2 low: assert MPU-to-Vidiot latch control and write U10 A | `$58E8-$58F8` |
| `$FD` | Bit 1 low: select Vidiot-to-MPU data and read U10 B | `$5904-$5913` |
| `$FF` | Release selections / idle | `$58DB`, `$58F5`, `$5913` |

## ROM routine map

### MPU (M6800-compatible code)

| Address | Routine | Verified behavior |
|---:|---|---|
| `$52AA-$536D` | Receive dispatch | Tests `$0052`, dispatches known byte classes, restores `$FF` empty sentinel |
| `$5396-$53A1` | Queue transmit | Blocks until `$0051==$FF`, then stores logical B byte |
| `$53A2-$53CC` | Link initialization | Sends logical `$F0`, accepts logical `$A0`, retries/discards otherwise |
| `$58BF-$5917` | Periodic transport | Polls status, encodes/transmits `$0051`, receives into `$0052`, acknowledges both paths |
| `$5955-$597B` | IRQ | Discriminates U10 CB1/CA1 interrupt sources and acknowledges by port read |
| `$597D` onward | Reset/SWI | Disables interrupts and begins diagnostics/initialization |
| `$5AF6-$5B17` | PIA initialization | Programs U10/U11 data directions and controls shown above |
| `$5B59-$5B5C` | Slot initialization | Sets `$0052` and `$0051` to `$FF` |

MPU vectors in the verified image are IRQ `$5955`, SWI/reset `$597D`, NMI `$5950`.

### Vidiot (MC6809)

| Address | Routine | Verified behavior |
|---:|---|---|
| `$8091-$80B0` | PIA initialization | Programs U7 and initializes status shadow/port A to `$03` |
| `$8123-$8136` | Link initialization | Waits for `$F0`, queues `$A0`, waits for end of repeated `$F0` |
| `$8A3A-$8A50` | Incoming dequeue | Blocking read from MPU-to-Vidiot 128-byte ring |
| `$8A52-$8A68` | Outgoing enqueue | Blocking write to Vidiot-to-MPU 128-byte ring |
| `$A01F-$A03C` | U7 status interrupt | Sets status bit 0 on CA1 flag or clears bit 1 on CA2 flag |
| `$A120-$A146` | Physical transmit | If outgoing ring non-empty and status bit 0 ready, writes latch and clears bit 0 |
| `$A147-$A198` | Physical receive/dispatch | Detects status bit 1 low, acknowledges, reads latch, handles fast classes or enqueues |
| `$8502-$8522` | Sound select | Presents low/high nibbles of `$A0-$BF` commands through U7 B |

The relevant vector words are `$FFF8->$801C` (IRQ), `$FFFA->$801F` (SWI),
`$FFFC->$E17C` (NMI), and `$FFFE->$E016` (reset); `$FFF6->$8019` reaches FIRQ.

## Handshake state machine

### MPU to Vidiot

1. A producer calls `$5396` and waits for MPU slot `$0051` to be `$FF`.
2. It stores one logical byte. The periodic service selects status with U11 A `$F7`.
3. If the outgoing-ready status permits transmission, `$58CB-$58D4` complements the
   logical byte's low nibble.
4. The MPU writes `$FB` to U11 A, writes the encoded byte to U10 A at `$58EC`, marks
   `$0051` empty, then releases with `$FF`.
5. The Vidiot U7 CA2/status interrupt clears status bit 1. Vidiot `$A147-$A15F`
   sees that state, sets bit 1 to acknowledge, and reads the latch.
6. `$D0-$D3` increment dedicated counters, `$A0-$BF` select sound, and all other
   values enter the incoming ring unless Vidiot mode bit `$602A.5` forces all values
   into that ring.

### Vidiot to MPU

1. A Vidiot producer places a logical byte in the outgoing ring through `$8A52`.
2. `$A120-$A144` waits for status bit 0 ready, advances the consumer, writes the byte
   to the latch at `$0000`, then clears status bit 0.
3. The MPU status poll observes data ready. It can receive only when `$0052==$FF`.
4. The MPU writes `$FD` to U11 A, reads U10 B at `$590D`, stores `$0052`, then
   releases with `$FF`.
5. Vidiot U7 CA1/status handling sets status bit 0, acknowledging that the MPU read
   the byte. MPU gameplay code later dispatches and restores `$0052` to `$FF`.

This is a transport acknowledgment per byte. It is not a separate semantic ACK
command, except for the explicit `$F0/$A0` startup negotiation.

## Protocol command table

`Logical` means the byte used by command producers and seen by the Vidiot ROM.
For MPU-to-Vidiot traffic, `MPU port` is the low-nibble-complemented U10 A value.

| Direction | Logical / encoding | Verified meaning or effect | Prerequisite / observation | Acknowledgment | Original ROM addresses | Status |
|---|---|---|---|---|---|---|
| MPU -> Vidiot | `$F0` / port `$FF` | Startup link request | Post-diagnostic initialization; observed frame 359 | Standard byte ACK plus Vidiot reply `$A0` | MPU `$53AF-$53C6`; Vidiot `$8123-$812C` | ROM + runtime verified |
| Vidiot -> MPU | `$A0` | Startup link reply | After Vidiot receives `$F0`; observed frame 507 | Standard Vidiot-to-MPU byte ACK | Vidiot `$812A-$812C`; MPU `$53BD-$53C1` | ROM + runtime verified |
| MPU -> Vidiot | `$D0-$D3` / ports `$DF-$DC` | Increment Vidiot counters `$604A-$604D`; not enqueued | Vidiot mode `$602A.5` clear | Standard byte ACK | Vidiot `$A169-$A178` | ROM verified class |
| MPU -> Vidiot | `$D0` / port `$DF` | Counter 0 increment; observed immediately after Rebounds | Started game, then Rebounds pulse | Standard byte ACK | MPU transport `$58EC`; Vidiot `$A169-$A178` | Runtime association; gameplay meaning not decoded |
| MPU -> Vidiot | `$D1` / port `$DE` | Counter 1 increment; brackets both energizer 2/3 observations | Pinball state established by Rebounds | Standard byte ACK | MPU `$58EC`; Vidiot `$A169-$A178` | Runtime association; exact semantic meaning unresolved |
| MPU -> Vidiot | `$A0-$BF` / low nibble complemented on port | Sound-selection class; command minus `$A0` is sent through U7 B | Vidiot mode `$602A.5` clear | Standard byte ACK | Vidiot `$A17A-$A187`, `$8025`, `$8502-$8522` | ROM verified class |
| MPU -> Vidiot | `$A5` / port `$AA` | Sound-class value observed after Rebounds | Immediately follows `$D0` | Standard byte ACK | Vidiot sound path above | Runtime verified byte; sound identity unresolved |
| MPU -> Vidiot | `$A6` / port `$A9` | Sound-class value common to energizers 2 and 3 | Between/preceding `$D1` values | Standard byte ACK | Vidiot sound path above | Runtime verified byte; sound identity unresolved |
| MPU -> Vidiot | Other values | Enqueued in incoming ring `$6130` | Unless Vidiot mode `$602A.5` forces all values to ring | Standard byte ACK | Vidiot `$A189-$A195` | ROM verified class |
| Vidiot -> MPU | `$A1` | Calls MPU handler `$1B0D` | Gameplay-state dependent | Standard byte ACK | MPU `$52B3-$52BA` | Dispatch verified; meaning unresolved |
| Vidiot -> MPU | `$A2` | Calls MPU handler `$1501` | Gameplay-state dependent | Standard byte ACK | MPU `$52BD-$52C4` | Dispatch verified; meaning unresolved |
| Vidiot -> MPU | `$A3` | Consumes an additional byte and enters conditional handlers | Gameplay-state dependent | Per-byte ACK | MPU `$5305-$5326`, `$537E-$5395` | ROM verified; payload meaning unresolved |
| Vidiot -> MPU | `$A4-$A7` | Applies masks `$EF/$DE/$BC/$78` respectively to battery RAM `$0248`, then calls `$5649` | Gameplay-state dependent | Standard byte ACK | MPU `$52C7-$52E3` | ROM verified; masked-field meanings unresolved |
| Vidiot -> MPU | `$A8` | Multi-byte state/data path; later queues `$DA` and `$D9` | Gameplay-state dependent | Per-byte ACK | MPU `$5328-$5368` | ROM verified; payload meaning unresolved |
| Vidiot -> MPU | `$B0-$B5` | Increment one of RAM counters `$000E-$0013`, set common flag | Gameplay-state dependent | Standard byte ACK | MPU `$52E6-$5303` | ROM verified; counter meanings unresolved |
| Vidiot -> MPU | `$B6` | Sets the same common flag without incrementing those six counters | Observed after Rebounds in test runs | Standard byte ACK | MPU `$52EA-$5303` | ROM + runtime verified; gameplay meaning unresolved |
| Internal MPU slots | `$FF` | Empty/no-byte sentinel in `$0051/$0052` | Internal only | Not a wire command in this role | MPU `$536B-$536D`, `$5B59-$5B5C` | ROM verified |

Coin/start produced a larger deterministic transaction sequence, including logical
`A0`, `F7`, `F1`, `F9`, `05`, `B1`, `F8`, `FB`, `F3`, `C6`, `C5`, and `CB` across
the coin and start windows. No individual semantics are assigned here because the
sequence combines state initialization, player start, display/game data, and sound.

## Controlled event matrix

All gameplay scenarios used the original MPU ROM and MAME input fields. No command
byte was written directly into CPU memory or either communication latch.

| Scenario | Input and prerequisite | Event-correlated logical traffic | Finding |
|---|---|---|---|
| Idle startup | Power-on | MPU `$F0`; Vidiot `$A0`; subsequent initialization sequence | Link negotiation verified |
| Coin/start | Coin 1 at frame 4800; start at 4860 | Multi-byte sequence recorded | Transport verified; individual meanings not assigned |
| Enter pinball motion | Rebounds at frame 5040 | MPU -> Vidiot `D0 A5` | Repeatable in each isolated scenario |
| Energizer 1 | Right top loop lane at frame 5160 | None during pulse | No distinct event proven in this state |
| Energizer 2 | Left inside outlane at frame 5160 | `D1 A6 D1` | Vidiot receives this sequence |
| Energizer 3 | Right inside outlane at frame 5160 | `D1 A6 D1` | Indistinguishable from energizer 2 on this link |
| Energizer 4 | Left top loop lane at frame 5160 | None during pulse | No distinct event proven in this state |
| Left saucer | Left maze saucer at frame 5160 | None during pulse | Required enable/state not established |
| Right saucer | Right maze saucer at frame 5160 | None during pulse | Required enable/state not established |
| Saucer prerequisite probes | Energizers 2,3,1,4, retries 1/4, then one saucer | No saucer-correlated transaction | Tested sequence was insufficient |
| Return to video | Available saucer prerequisite probes | State transition not reproducibly reached | Unverified |

Periodic Vidiot-to-MPU values such as `$B6` and `$B1` occur later in these runs. They
are retained in the CSVs, but are not labeled as acknowledgments of a particular
switch without a controlled timing/state comparison that proves that association.

## Runtime instrumentation

`tools/mame/protocol_api_probe.lua` records the installed MAME version's device,
address-space, state and input-field API. `tools/mame/protocol_trace.lua` installs
observing read/write taps over MPU U10/U11, the Vidiot latch window and Vidiot U7.
It records frame, CPU, PC, access, address, value, scenario and detail as CSV. Its
only active operations are `set_value`/`clear_value` on named MAME input fields.

Example:

```bash
BPDX_TRACE_OUT=/tmp/energizer_2.csv \
BPDX_SCENARIO=energizer_2 \
mame babypac -rompath roms -video none -sound none -nothrottle \
  -skip_gameinfo -autoboot_script tools/mame/protocol_trace.lua \
  -seconds_to_run 95
```

Use `BPDX_TRACE_LEVEL=all` for unfiltered PIA traffic. The default `protocol` level
deduplicates configuration and repetitive status values while retaining byte and
input transitions. Extract bounded evidence without changing sequence numbers:

```bash
python3 tools/analysis/extract_protocol_capture.py \
  /tmp/energizer_2.csv /tmp/energizer_2_slice.csv \
  --first-frame 5030 --last-frame 5220
```

Machine-readable evidence and its manifest are under
`analysis/protocol/captures/0001/`.

## Unresolved questions

1. What original game-state conditions enable energizers 1/4 and the two return
   saucers, and does either saucer eventually generate a distinct link value?
2. What semantic game meanings belong to `$D0-$D3`, `$A1-$A8`, and `$B0-$B6` beyond
   their verified implementation effects?
3. Which generic ring commands carry score, player, ball, maze state and transition
   data, including any multi-byte framing rules?
4. What exact physical-board polarity and timing are present on each data/status bit?
5. Do alternate original ROM revisions change any command, prerequisite or timing?

## Recommended next engineering task

Build a repeatable original-game state driver—not a virtual MPU—that reaches each
saucer-ready state through authentic switch inputs, while adding ring-producer and
ring-consumer taps at the verified ROM addresses. Correlate those runs with a
non-invasive logic-analyzer capture on the cabinet's communication connector. That
will resolve prerequisites, multi-byte boundaries and real-board polarity before a
virtual MPU or DX gameplay command layer is designed.
