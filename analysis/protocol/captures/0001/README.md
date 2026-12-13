# Prompt 0001 MAME transaction captures

These CSV files are frame-bounded extracts produced by
`tools/mame/protocol_trace.lua` and `tools/analysis/extract_protocol_capture.py`.
They contain bus observations and authentic MAME input-field pulses, not ROM data or
direct writes to CPU memory.

Environment: MAME 0.276, `babypac` set 1, video and sound disabled, throttling
disabled, original MPU and Vidiot ROMs.  Each gameplay scenario began from a copy of
the same initialized MAME NVRAM baseline.  The NVRAM image is not committed.

The trace PC is sampled from the CPU during the tap callback and normally points just
after the bus instruction.  For example, callback PC `$58EE` corresponds to the MPU
`STAA $88` at `$58EC`, and callback PC `$A162` corresponds to the Vidiot
`LDA $0000` at `$A15F`.

Capture purpose:

- `idle_startup.csv`: power-on diagnostics, initialization, and first transport traffic.
- `coin_start.csv`: coin and one-player-start input transaction window.
- `energizer_1.csv` through `energizer_4.csv`: one isolated playfield switch each,
  after coin/start and an authentic Rebounds switch transition into pinball play.
- `left_saucer.csv` and `right_saucer.csv`: isolated saucer switches in the same state.
- `*_saucer_prerequisite_probe.csv`: Rebounds, energizers 2/3/1/4, retries of 1/4,
  then the named saucer.  These probes did not establish the original saucer-enable
  prerequisite and are retained as negative evidence.

The complete raw traces were intentionally not committed because they contain bulky,
repetitive PIA diagnostics.  The extraction script is deterministic and preserves the
CSV schema and original sequence numbers.

## Integrity manifest

| Capture | Lines | SHA-256 |
|---|---:|---|
| `coin_start.csv` | 109 | `3c843504f434ae070d834baa42013d467b213d7dada8133a6fb5389fcf794cb6` |
| `energizer_1.csv` | 72 | `6cf3d473a343f7d13a82927f22cd265f2c2b07f557c87d030b178a53a1bfb6a5` |
| `energizer_2.csv` | 112 | `1164c8e58bd62bb0f14c2f35865dbe74fb17160a2fc0ac495d2f030683f41fb4` |
| `energizer_3.csv` | 112 | `17d40cb3f37f7245410ab2c671975491eba9638d7090379e3c56239458547788` |
| `energizer_4.csv` | 72 | `deb54e9de8397884bad6cb9b8877373216bc1dfec0b3d0faa695c302f540a114` |
| `idle_startup.csv` | 2,246 | `0e07c2af6d151112c7ebeeff90d805348d7d5ecb05f89a06f0e4d6bb55edcabc` |
| `left_saucer.csv` | 72 | `a3455498fe57cc74020d2c13a846a58292b4107664f18552e50bf28aded82e16` |
| `left_saucer_prerequisite_probe.csv` | 235 | `b023a625875ef4a55205c9a080d37733008d5805e94ab0df8ed8af5a0836306d` |
| `right_saucer.csv` | 72 | `eaff2ccebe7e0a7605752776447367f61a9f4cb58a65acfb80c5ed39769f736b` |
| `right_saucer_prerequisite_probe.csv` | 235 | `17643fe4a05e91adde46fa0c97e1211df87e3e174837b8ff30451a9375c25592` |

Line counts include the CSV header.
