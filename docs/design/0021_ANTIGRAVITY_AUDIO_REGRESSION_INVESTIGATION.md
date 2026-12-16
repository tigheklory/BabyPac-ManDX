# Prompt 0021 — Read-Only Audio Regression Investigation

Investigation Prompt ID: `BABY-PAC-MAN-DX-TIGHE-USE-ONLY-INCREMENTAL-NO-REUSED-UNIQUE-PROMT-ID-0021`  
Preservation Prompt ID: `BABY-PAC-MAN-DX-TIGHE-USE-ONLY-INCREMENTAL-NO-REUSED-UNIQUE-PROMT-ID-0022`  
Date: 2026-12-15 (America/New_York)  
Investigator mode: Read-only technical investigation (no repository code, ROMs, builds, configs, or ledger/log entries modified during Prompt 0021; this file is the sole authorized output created under Prompt 0022).

## Executive summary

- **Verified fact**: Across deterministic, isolated MAME 0.276 runs (`-video none -sound none -nothrottle -wavwrite`) spanning 6,200 frames (`bpdx0019_relocation_validation.lua`) and 6,400 frames (extended Coin, Start, maze movement, Rebounds, left/right Inside Outlanes, and Cheap Squeak Sound Test), the original archive (`roms/babypac.zip`), an identically packaged stock control archive, and the Prompt 0019 relocated archive (`artifacts/semantic/experiments/0019-sat-accessor-swap/mame-roms/babypac.zip`) produced **bit-for-bit identical** 48 kHz 16-bit stereo PCM WAV output, identical Vidiot PIA U7 Port B (`$2002`) sound-command writes, identical MC6803 Port 1 (`$0002` DAC) write streams, and identical 512-byte NVRAM output.
- **Verified fact**: Six of the seven archive members (including sound MC6803 ROM `891-12-u29.764` and both MPU ROMs) are SHA-256 identical. All 214 byte differences in Vidiot `891-11-u10.764` are accounted for (`$A000` checksum byte `$08 -> $AF`, 16 swapped bytes across `$BC5B-$BC6E`, and 197 repaired `JSR`/`JMP` operand bytes).
- **Verified fact**: Static full-ROM scans and F9DASM disassembly show `$A000` is read solely by the `$E032-$E06D` startup ROM checksum loop (linked from `$C00D`), and no alternate branches, PCR references, DP mutations, or `#$BC` loads target `$BC5B-$BC6E`.
- **Important boundary**: Identical emulated WAV/trace output in headless MAME **does not invalidate** Tighe's observed live audio problem during manual MAME testing, which **remains unresolved**. Live WSLg `-sound auto` / `-window` playback could not be tested inside the sandboxed environment, and later gameplay states beyond the 6,400-frame script were not exercised.

---

## 1. Preserved Prompt 0020 partial artifacts

Inspected without modification:

- Directory: `artifacts/analysis/0020-audio-regression/`
- Contents:
  - `config-original/` (empty directory)
  - `config-relocated/` (empty directory)
  - `original-showconfig.txt` (9,511 bytes)
  - `relocated-showconfig.txt` (9,572 bytes)
- `diff -u` between `original-showconfig.txt` and `relocated-showconfig.txt` showed only three differing options:
  - `rompath`: `/home/tighe/projects/BabyPac-ManDX/roms` vs `/home/tighe/projects/BabyPac-ManDX/artifacts/semantic/experiments/0019-sat-accessor-swap/mame-roms`
  - `cfg_directory`: `.../0020-audio-regression/config-original` vs `.../0020-audio-regression/config-relocated`
  - `nvram_directory`: `.../0020-audio-regression/nvram-original` vs `.../0020-audio-regression/nvram-relocated`

---

## 2. Archive member comparison (SHA-256 and ZIP metadata)

### ZIP metadata (`unzip -l -v`)

- `roms/babypac.zip`: `TORRENTZIPPED-E56C5B33`, `Defl:X`, timestamps `1996-12-24 23:32`, total compressed 25,630 bytes across 7 files (49,152 uncompressed bytes).
- `artifacts/semantic/experiments/0019-sat-accessor-swap/mame-roms/babypac.zip`: `Defl:N`, timestamps `1980-01-01 00:00` (written by `_write_mame_archive` in `tools/semantic/build_sat_accessor_relocation.py`), total compressed 25,677 bytes across 7 files (49,152 uncompressed bytes).

### Decompressed member hashes (`Verified fact`)

| Member | Length | Identical? | Original SHA-256 | Relocated SHA-256 |
|---|---:|---|---|---|
| `891-05-u11.764` | 8192 | Yes | `dbf6327e882b3c764225c09fa4ab1f5a783ab7cda87da0eba0f2be8e3d0a9852` | `dbf6327e882b3c764225c09fa4ab1f5a783ab7cda87da0eba0f2be8e3d0a9852` |
| `891-06-u12.764` | 8192 | Yes | `3addad9cbcdc90534633bb4c18bd84795d370b4b5451166d448037f0663e04dc` | `3addad9cbcdc90534633bb4c18bd84795d370b4b5451166d448037f0663e04dc` |
| `891-11-u10.764` | 8192 | **No** | `ec0986073df17adcb9a38a77a9d5e7a8294def9b0144adaa14942335a145e379` | `1565f8208626e820d9e7698ca9623665052fe5157dbde7bcb0d098662a7b7ff5` |
| `891-12-u29.764` | 8192 | Yes | `8cc9631dfd97bae0f83dedc64a2b9d68cbc81e121b97ef1ae42de27545602f2d` | `8cc9631dfd97bae0f83dedc64a2b9d68cbc81e121b97ef1ae42de27545602f2d` |
| `891-16-u09.764` | 8192 | Yes | `b80e79a5661d4cef39d6956d216b47646814a79d0e1aff111033681b91cc9810` | `b80e79a5661d4cef39d6956d216b47646814a79d0e1aff111033681b91cc9810` |
| `891-u2.732` | 4096 | Yes | `18208e4c9a72bd24d5922bb3f7cf1d7330eadb76da9d05b48b66423e1ecae954` | `18208e4c9a72bd24d5922bb3f7cf1d7330eadb76da9d05b48b66423e1ecae954` |
| `891-u6.732` | 4096 | Yes | `878a53d418a33d998c75d921c2ca8ab938bd0bb1715743838de0890854df7ac2` | `878a53d418a33d998c75d921c2ca8ab938bd0bb1715743838de0890854df7ac2` |

Sound ROM `891-12-u29.764` (MC6803), both MPU ROMs (`891-u2.732`, `891-u6.732`), and Vidiot U9/U11/U12 are byte-for-byte identical.

---

## 3. Independent audit of all 214 modified U10 bytes

Using Python to compare decompressed `891-11-u10.764` against `artifacts/semantic/experiments/0019-sat-accessor-swap/reference_repairs.json` and `integrity_repairs.json`:

- **Total physical byte differences in U10**: `214`
- **Checksum compensation repair**: `1` byte at `$A000` (file offset `0x0000`), `0x08 -> 0xAF` (`checksum-u10`).
- **Reference repairs**: `197` records (195 `JSR extended` opcode `0xBD` in `A03D`; 2 `JMP extended` opcode `0x7E` at `A016` and `A019`), accounting for `197` changed operand low bytes (`$BC5B -> $BC64` and `$BC66 -> $BC5B`; all source/target pairs remain in page `$BC`).
- **Relocated SAT block swap**: Within the 20-byte window `$BC5B-$BC6E` (U10 offsets `0x1C5B..0x1C6E`):
  - `u10_reloc[0x1C5B:0x1C64] == u10_orig[0x1C66:0x1C6F]` (9-byte SAT write accessor moved to `$BC5B-$BC63`).
  - `u10_reloc[0x1C64:0x1C6F] == u10_orig[0x1C5B:0x1C66]` (11-byte SAT read accessor moved to `$BC64-$BC6E`).
  - `16` of the 20 physical positions changed value.
- **Unaccounted differences**: `0` (`set()`); **extra accounted positions**: `0` (`set()`).

Reproducible audit script:

```python
import json
import zipfile

with zipfile.ZipFile("roms/babypac.zip") as a, zipfile.ZipFile(
    "artifacts/semantic/experiments/0019-sat-accessor-swap/mame-roms/babypac.zip"
) as b:
    u10_orig = a.read("891-11-u10.764")
    u10_reloc = b.read("891-11-u10.764")

with open("artifacts/semantic/experiments/0019-sat-accessor-swap/reference_repairs.json") as f:
    repairs = json.load(f)["repairs"]
with open("artifacts/semantic/experiments/0019-sat-accessor-swap/integrity_repairs.json") as f:
    integ = json.load(f)["repairs"]

actual_diffs = {i for i in range(8192) if u10_orig[i] != u10_reloc[i]}
accounted = {}

for r in integ:
    off = int(r["source_original"], 16) - 0xA000
    assert u10_orig[off] == int(r["original_hex"], 16)
    assert u10_reloc[off] == int(r["output_hex"], 16)
    accounted[off] = "checksum_A000"

for r in repairs:
    src = int(r["source_original"], 16)
    orig_bytes = bytes.fromhex(r["original_hex"])
    out_bytes = bytes.fromhex(r["output_hex"])
    assert len(orig_bytes) == 3 and len(out_bytes) == 3
    for k in range(3):
        off = (src - 0xA000) + k
        assert u10_orig[off] == orig_bytes[k]
        assert u10_reloc[off] == out_bytes[k]
        if orig_bytes[k] != out_bytes[k]:
            assert off not in accounted
            accounted[off] = f"ref_{r['reference_id']}"

assert u10_reloc[0x1C5B:0x1C64] == u10_orig[0x1C66:0x1C6F]
assert u10_reloc[0x1C64:0x1C6F] == u10_orig[0x1C5B:0x1C66]
for off in range(0x1C5B, 0x1C6F):
    if u10_orig[off] != u10_reloc[off]:
        assert off not in accounted
        accounted[off] = "sat_swap"

assert actual_diffs == set(accounted.keys())
print(len(actual_diffs), len(accounted))
```

---

## 4. Checksum compensation (`$A000`) and static reference analysis

### `$A000` purpose (`Disassembly conclusion`)

- F9DASM disassembly of `$E032-$E06D` confirms the reset self-test initializes `LDX #$E000`, reads page count `$0C,X` (`$20` = 32 pages = 8 KiB), sums all 8,192 bytes via `ADDA ,X+`, requires `(sum + 1) & 0xFF == 0` (`INCA` / `BNE $E04D`), pulses PIA U7 CB2 (`$2003` = `$3C` then `$34`), and advances to the next member link via `LDX $0D,X`.
- Header links across the four 8 KiB Vidiot ROMs:
  - `$E00D` (U12) -> `$C000`
  - `$C00D` (U11) -> `$A000`
  - `$A00D` (U10) -> `$8000`
  - `$800D` (U9) -> `$0000` (terminator)
- Big-endian scan of the full 32 KiB Vidiot image (`$8000-$FFFF`) for `0xA000` finds only four occurrences: `$C00D` (the U11 header link pointer), plus bitmap/pattern data at `$E40C`, `$E4FC`, and `$F757`:
  - `$E40C` context: `50 00 0f f0 00 55 55 50 a0 00 0f f0 85 5a 55 55 0f ff`
  - `$E4FC` context: `aa 08 80 55 55 0f ff 0a a0 00 00 50 50 f0 aa 0f f0 55`
  - `$F757` context: `00 00 00 00 00 80 88 90 a0 00 3c 00 a0 90 88 80 00 00`
- Scanning for `LDX`/`LDU`/`LDY`/`LDS` immediate loads of `#$8000`, `#$A000`, `#$C000`, or `#$E000` finds only `LDX #$E000` at `$E032`.
- Scanning Ghidra `artifacts/ghidra/vidiot-set1/functions/` and `xrefs.tsv` for `a000` yields zero matches. Words matching `0x9FFF` (`$8787`, `$9C72`, `$E130`, `$E195`) are `JMP [$FFFE]`, bitmap padding, `JMP [$FFF0]`, and `JMP [$FFF2]`. Words matching `0xA001..0xA00F` (`$8066`, `$E3BB`, `$E3E5`, `$E56D`, `$E717`, `$E805`) are table strides or bitmap data.
- **Conclusion**: Changing `$A000` from `$08` to `$AF` modifies only the U10 additive checksum compensation byte; execution cycle counts in `$E032-$E06D` are unchanged.

### Static scan for missed `$BC5B-$BC6E` references (`Verified fact`)

Scans over the complete 32 KiB Vidiot binary (`$8000-$FFFF`) checked all alternative MC6809 addressing forms:

- Long relative branches (`$16` `LBRA`, `$17` `LBSR`, `$10 20..2F`): `0` targets in `$BC5B-$BC6E`.
- 16-bit PCR postbytes (`$8D`, `$9D`): `0` targets in `$BC5B-$BC6E` or `$A000-$A001`.
- 8-bit PCR postbytes (`$8C`, `$9C`) within ±140 bytes of `$BC5B-$BC6E`: `0` hits.
- Short relative branches (`$20..$2F`, `$8D`) within ±135 bytes of `$BC5B-$BC6E`: two raw byte pairs (`0x22` at `$BC33`, `0x20` at `$BCD5`) were inspected in F9DASM output `$BC00-$BD00` and confirmed to be immediate operand bytes (`$BC32: C5 22` = `BITB #$22`, `$BCD4: C6 20` = `LDB #$20`), not instructions.
- `TFR`/`EXG` targeting `DP`: never sets `DP=$BC`.
- `LDA`/`LDB #$BC` (`86 BC` / `C6 BC`): `0` occurrences in the entire 32 KiB ROM.
- Note on `$BC53-$BC58` immediately preceding `$BC5B`: `LDA #$16; JSR $8025` (sound select); `JMP $AA81` (unconditional jump, no fall-through into `$BC5B`).

<details>
<summary>Reproducible Python static-verification scan script</summary>

```python
import zipfile

with zipfile.ZipFile("roms/babypac.zip") as a:
    vid = (
        a.read("891-16-u09.764")
        + a.read("891-11-u10.764")
        + a.read("891-05-u11.764")
        + a.read("891-06-u12.764")
    )

# Long relative branches targeting $BC5B-$BC6E
for i in range(len(vid) - 3):
    pc = 0x8000 + i
    if vid[i] in (0x16, 0x17):
        off = int.from_bytes(vid[i + 1 : i + 3], "big", signed=True)
        tgt = (pc + 3 + off) & 0xFFFF
        assert not (0xBC5B <= tgt <= 0xBC6E)
    if vid[i] == 0x10 and 0x20 <= vid[i + 1] <= 0x2F and i + 4 <= len(vid):
        off = int.from_bytes(vid[i + 2 : i + 4], "big", signed=True)
        tgt = (pc + 4 + off) & 0xFFFF
        assert not (0xBC5B <= tgt <= 0xBC6E)

# 16-bit PCR postbytes (0x8D, 0x9D)
for i in range(len(vid) - 3):
    if vid[i] in (0x8D, 0x9D):
        pc = 0x8000 + i
        off = int.from_bytes(vid[i + 1 : i + 3], "big", signed=True)
        tgt = (pc + 3 + off) & 0xFFFF
        assert not (0xBC5B <= tgt <= 0xBC6E or 0xA000 <= tgt <= 0xA001)

# 8-bit PCR postbytes (0x8C, 0x9C) near $BC5B-$BC6E
for i in range(max(0, 0xBC5B - 0x8000 - 140), min(len(vid) - 2, 0xBC6E - 0x8000 + 140)):
    if vid[i] in (0x8C, 0x9C):
        pc = 0x8000 + i
        off = int.from_bytes(vid[i + 1 : i + 2], "big", signed=True)
        tgt = (pc + 2 + off) & 0xFFFF
        assert not (0xBC5B <= tgt <= 0xBC6E)

# LDA/LDB #$BC
for i in range(len(vid) - 1):
    assert not (vid[i] in (0x86, 0xC6) and vid[i + 1] == 0xBC)
```

</details>

---

## 5. MAME configuration and packaging comparison

- `tools/mame/common.sh` selects `mame_bin` (`mame`), `rompath=${BPDX_ROMPATH:-$root/roms}`, and `set_name=${BPDX_SET:-babypac}`.
- `tools/mame/run.sh` executes:
  `"$mame_bin" "$set_name" -rompath "$rompath" -window -skip_gameinfo "$@"`
- Both original and relocated manual launches share `set_name=babypac`, `/etc/mame/mame.ini` defaults (`video opengl`, `sound auto`, `audio_latency 2`, `throttle 1`, `audiodriver auto`, `cfg_directory $HOME/.mame/cfg`, `nvram_directory $HOME/.mame/nvram`), and differ only in `rompath` and MAME's expected checksum warning on `891-11-u10.764` (`CRC(a933cbae) SHA1(16a40508502e89eaed3f4f102221f43afdac2634)` vs expected `CRC(28f4df8b) SHA1(bd6a3598c2c90b5a3a59327616d2f5b9940d98bc)`).
- Live `-sound auto` check in the sandbox (`mame babypac -rompath "$PWD/roms" -video none -sound auto -verbose -seconds_to_run 2 ...`) failed to open audio (`Current Videodriver: offscreen`, `Audio: Driver is alsa`, `ALSA: Couldn't open audio device: No such file or directory`, `PortAudio: API ALSA has 0 devices`, `jack server is not running`, terminating with exit `Segmentation fault`). Because live audio output is unavailable inside the sandbox, host-side audio output behavior could not be observed directly.
- `$HOME/.mame/` was not present/accessible in the sandbox (`ls -la ~/.mame/` returned non-existent).

---

## 6. Stock control archive and isolated MAME audio comparisons

All MAME tests ran inside `/tmp/bpdx-0021-audio.0oZHBo/` with isolated `-homepath`, `-cfg_directory`, `-nvram_directory`, `-state_directory`, `-input_directory`, `-snapshot_directory`, `-diff_directory`, `-comment_directory`, `-video none -sound none -nothrottle -skip_gameinfo`, and `-wavwrite`.

### Stock control ZIP build

A stock control archive (`control-roms/babypac.zip`) was constructed from unmodified `roms/babypac.zip` members using the exact packaging parameters of `_write_mame_archive()` in `tools/semantic/build_sat_accessor_relocation.py` (`zipfile.ZIP_DEFLATED`, `compresslevel=9`, `date_time=(1980, 1, 1, 0, 0, 0)`, `external_attr=0o100644 << 16`, sorted names).

### Suite A — Prompt 0019 validation scenario (6,200 frames, `bpdx0019_relocation_validation.lua`)

Inputs: Coin 1 (frame 4800), 1 Player Start (frame 4860), P1 Right/Up/Left/Down (frames 4920–5320), death/respawn through frame 6200.

| Run | WAV file | WAV SHA-256 | RAM trace CSV SHA-256 |
|---|---|---|---|
| Original (`roms/babypac.zip`) | `orig.wav` (19,864,364 bytes) | `bf482a113b5df5730a011839589c3c75dfd3cba8aed49372766ff0d5ca9bd983` | `7bbe30db2d3c284a3755e8da30c6ca93bbe708ba10d131be78f5ca79cb7d6df3` |
| Stock control (`control-roms/babypac.zip`) | `ctrl.wav` (19,864,364 bytes) | `bf482a113b5df5730a011839589c3c75dfd3cba8aed49372766ff0d5ca9bd983` | `7bbe30db2d3c284a3755e8da30c6ca93bbe708ba10d131be78f5ca79cb7d6df3` |
| Relocated (`0019-sat-accessor-swap`) | `reloc.wav` (19,864,364 bytes) | `bf482a113b5df5730a011839589c3c75dfd3cba8aed49372766ff0d5ca9bd983` | `7bbe30db2d3c284a3755e8da30c6ca93bbe708ba10d131be78f5ca79cb7d6df3` |

- **WAV format & signal stats** (`orig.wav`): 2 channels, 16-bit PCM (`sampwidth=2`), 48,000 Hz, 4,966,080 frames (~103.46s), `min=-32767`, `max=32511`, `9,853,236` nonzero samples out of `9,932,160`.
- **Audio timeline (mono channel, 0.5s windows)**:
  - `0.0s..79.5s` (frames `0..4770`): silent resting DAC DC (`mean=-32578.0`, `ac_rms=0.0`)
  - `80.0s..84.5s` (frames `4800..5070`): Coin + Start jingle (`ac_rms` `9,822`–`23,305`)
  - `85.0s..88.0s` (frames `5100..5280`): Siren + dot playback (`ac_rms` `14,287`–`16,414`)
  - `89.0s..91.0s` (frames `5340..5460`): Death sound (`ac_rms` `10,013`–`18,303`)
  - `91.5s..96.0s` (frames `5490..5760`): Post-death silence (`mean=-255.0`, `ac_rms=0.0`)
  - `96.5s..103.0s` (frames `5790..6180`): Respawn siren / active audio (`ac_rms` `9,617`–`19,015`)
- **NVRAM comparison**: `nvram-orig/babypac/nvram` and `nvram-reloc/babypac/nvram` are both 512 bytes with identical SHA-256 `fdd88a5720c385f392d8f5bdd562a8e4ef67fdbf7f3a3425f895aa2007a0634e`. `cfg-orig/babypac.cfg` and `cfg-reloc/babypac.cfg` are identical.

### Suite B — Extended gameplay, pinball, and Sound Test (6,400 frames)

Inputs: Coin 1 (`4800`), 1 Player Start (`4860`), P1 Left (`4920`), P1 Up (`5040`), P1 Right (`5100`), Rebounds (`5280`), L. Inside Outlane (`5360`), R. Inside Outlane (`5440`), and `:cheap_squeak:SW1` Sound Test (`5600`).

#### Authored diagnostic Lua (initial version with GC bug, preserved for provenance)

In `sound_trace.lua`, `tap_u7b` and `tap_p1` were stored only in `local` variables. Lua garbage-collected the tap objects around frame 202 at slightly different points between runs (`p1_count=173` vs `p1_count=254`), even though `orig2.wav` and `reloc2.wav` still matched bit-for-bit (`9175b89a92d77319974aaef62e36269b38fe3c3a518b26dfa557c2cdbadd2ca0`, 5,126,400 frames, 20,505,644 bytes).

```lua
local out_path = assert(os.getenv("BPDX_SOUND_TRACE"))
local out = assert(io.open(out_path, "w"))
local videocpu = assert(manager.machine.devices[":videocpu"])
local vprog = assert(videocpu.spaces["program"])
local audiocpu = assert(manager.machine.devices[":cheap_squeak:cpu"])
local aprog = assert(audiocpu.spaces["program"])
local frame = 0

local function pc_of(dev)
    local p = dev.state["PC"]
    return p and string.format("%04X", p.value) or ""
end

local tap_u7b = vprog:install_write_tap(0x2002, 0x2003, "u7b", function(offset, data, mask)
    out:write(string.format("%d,vidiot,%s,%04X,%02X\n", frame, pc_of(videocpu), offset, data))
end)

-- Log first 200 and summary/hash of MC6803 port 1 writes ($0002 is P1DR on 6803)
local p1_count = 0
local p1_xor = 0
local p1_sum = 0
local tap_p1 = aprog:install_write_tap(0x0002, 0x0002, "m6803_p1", function(offset, data, mask)
    p1_count = p1_count + 1
    p1_sum = (p1_sum + data) & 0xFFFFFFFF
    p1_xor = p1_xor ~ ((data + p1_count) & 0xFFFF)
    if p1_count <= 200 then
        out:write(string.format("%d,audiocpu,%s,%04X,%02X\n", frame, pc_of(audiocpu), offset, data))
    end
end)

local function field(port, name)
    return assert(assert(manager.machine.ioport.ports[port]).fields[name])
end

local actions = {}
local function pulse(at, duration, port, name)
    actions[at] = actions[at] or {}
    actions[at + duration] = actions[at + duration] or {}
    actions[at][#actions[at] + 1] = {field(port, name), true}
    actions[at + duration][#actions[at + duration] + 1] = {field(port, name), false}
end

-- Authentic inputs: Coin, Start, maze moves, then Rebounds (pinball) + Energizer 2 & 3, then Sound Test
pulse(4800, 4, ":X1", "Coin 1")
pulse(4860, 4, ":X0", "1 Player Start")
pulse(4920, 120, ":JOY", "P1 Left")
pulse(5040, 60, ":JOY", "P1 Up")
pulse(5100, 120, ":JOY", "P1 Right")
pulse(5280, 6, ":X0", "Rebounds")
pulse(5360, 6, ":X2", "L. Inside Outlane")
pulse(5440, 6, ":X2", "R. Inside Outlane")
pulse(5600, 6, ":cheap_squeak:SW1", "Sound Test")

emu.register_frame_done(function()
    frame = frame + 1
    for _, action in ipairs(actions[frame] or {}) do
        if action[2] then action[1]:set_value(1) else action[1]:clear_value() end
    end
    if frame == 6400 then
        out:write(string.format("SUMMARY,p1_count=%d,p1_sum=%08X,p1_xor=%08X\n", p1_count, p1_sum, p1_xor))
        out:flush()
        manager.machine:exit()
    end
end, "frame")

emu.add_machine_stop_notifier(function()
    out:flush()
    out:close()
end)
```

#### Corrected diagnostic Lua (`sound_trace_fixed.lua`, retaining taps in `_G.bpdx_taps`)

Retaining tap handles in `_G.bpdx_taps` prevented garbage collection across all 6,400 frames:

```lua
local out_path = assert(os.getenv("BPDX_SOUND_TRACE"))
local out = assert(io.open(out_path, "w"))
local videocpu = assert(manager.machine.devices[":videocpu"])
local vprog = assert(videocpu.spaces["program"])
local audiocpu = assert(manager.machine.devices[":cheap_squeak:cpu"])
local aprog = assert(audiocpu.spaces["program"])
local frame = 0
_G.bpdx_taps = {}

local function pc_of(dev)
    local p = dev.state["PC"]
    return p and string.format("%04X", p.value) or ""
end

_G.bpdx_taps[#_G.bpdx_taps + 1] = vprog:install_write_tap(0x2002, 0x2003, "u7b", function(offset, data, mask)
    if offset == 0x2002 and data ~= 0xFF and data ~= 0x0F then
        out:write(string.format("%d,vidiot,%s,%04X,%02X\n", frame, pc_of(videocpu), offset, data))
    end
end)

local p1_count = 0
local p1_hash = 2166136261
_G.bpdx_taps[#_G.bpdx_taps + 1] = aprog:install_write_tap(0x0002, 0x0002, "m6803_p1", function(offset, data, mask)
    p1_count = p1_count + 1
    p1_hash = ((p1_hash ~ data) * 16777619) & 0xFFFFFFFF
end)

local function field(port, name)
    return assert(assert(manager.machine.ioport.ports[port]).fields[name])
end

local actions = {}
local function pulse(at, duration, port, name)
    actions[at] = actions[at] or {}
    actions[at + duration] = actions[at + duration] or {}
    actions[at][#actions[at] + 1] = {field(port, name), true}
    actions[at + duration][#actions[at + duration] + 1] = {field(port, name), false}
end

pulse(4800, 4, ":X1", "Coin 1")
pulse(4860, 4, ":X0", "1 Player Start")
pulse(4920, 120, ":JOY", "P1 Left")
pulse(5040, 60, ":JOY", "P1 Up")
pulse(5100, 120, ":JOY", "P1 Right")
pulse(5280, 6, ":X0", "Rebounds")
pulse(5360, 6, ":X2", "L. Inside Outlane")
pulse(5440, 6, ":X2", "R. Inside Outlane")
pulse(5600, 6, ":cheap_squeak:SW1", "Sound Test")

emu.register_frame_done(function()
    frame = frame + 1
    for _, action in ipairs(actions[frame] or {}) do
        if action[2] then action[1]:set_value(1) else action[1]:clear_value() end
    end
    if frame == 6400 then
        out:write(string.format("SUMMARY,p1_count=%d,p1_fnv1a=%08X\n", p1_count, p1_hash))
        out:flush()
        manager.machine:exit()
    end
end, "frame")

emu.add_machine_stop_notifier(function()
    out:flush()
    out:close()
end)
```

#### Suite B verified results

| Metric | Original | Relocated |
|---|---|---|
| `wavwrite` SHA-256 (5,126,400 frames) | `9175b89a92d77319974aaef62e36269b38fe3c3a518b26dfa557c2cdbadd2ca0` | `9175b89a92d77319974aaef62e36269b38fe3c3a518b26dfa557c2cdbadd2ca0` |
| Sound trace CSV (`orig_snd2.csv` / `reloc_snd2.csv`) | `b203e7dcad7bd39c66878d3ff5f937dace4e966f639ab74355e82176e034d114` (567 lines, 13,682 bytes) | `b203e7dcad7bd39c66878d3ff5f937dace4e966f639ab74355e82176e034d114` (567 lines, 13,682 bytes) |
| Logged Vidiot `$2002` writes | 566 rows | 566 rows |
| MC6803 Port 1 (`$0002` DAC) writes | 121,370 (`FNV-1a=8DFC7AAB`) | 121,370 (`FNV-1a=8DFC7AAB`) |

---

## 7. Exact reproducible MAME harness command

Run from repository root with an isolated temporary root `TMPDIR`:

```bash
TMPDIR=$(mktemp -d /tmp/bpdx-0021-audio.XXXXXX)
mkdir -p "$TMPDIR/control-roms" "$TMPDIR/cfg-orig" "$TMPDIR/nvram-orig" \
  "$TMPDIR/cfg-ctrl" "$TMPDIR/nvram-ctrl" "$TMPDIR/cfg-reloc" "$TMPDIR/nvram-reloc" \
  "$TMPDIR/home" "$TMPDIR/sta" "$TMPDIR/inp" "$TMPDIR/snap" "$TMPDIR/diff" "$TMPDIR/comments"

python3 -c '
import zipfile, sys
src_zip, dst_zip = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(src_zip) as source, zipfile.ZipFile(
    dst_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
) as output:
    for name in sorted(source.namelist()):
        data = source.read(name)
        info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o100644 << 16
        output.writestr(info, data)
' "roms/babypac.zip" "$TMPDIR/control-roms/babypac.zip"

cp tools/mame/bpdx0019_relocation_validation.lua "$TMPDIR/test.lua"

common_args=(
  -video none -sound none -nothrottle
  -homepath "$TMPDIR/home"
  -state_directory "$TMPDIR/sta"
  -input_directory "$TMPDIR/inp"
  -snapshot_directory "$TMPDIR/snap"
  -diff_directory "$TMPDIR/diff"
  -comment_directory "$TMPDIR/comments"
  -skip_gameinfo
  -autoboot_script "$TMPDIR/test.lua"
)

BPDX_0019_TRACE_OUT="$TMPDIR/orig.csv" mame babypac -rompath "$PWD/roms" \
  -cfg_directory "$TMPDIR/cfg-orig" -nvram_directory "$TMPDIR/nvram-orig" \
  -wavwrite "$TMPDIR/orig.wav" "${common_args[@]}" >"$TMPDIR/orig.log" 2>&1

BPDX_0019_TRACE_OUT="$TMPDIR/ctrl.csv" mame babypac -rompath "$TMPDIR/control-roms" \
  -cfg_directory "$TMPDIR/cfg-ctrl" -nvram_directory "$TMPDIR/nvram-ctrl" \
  -wavwrite "$TMPDIR/ctrl.wav" "${common_args[@]}" >"$TMPDIR/ctrl.log" 2>&1

BPDX_0019_TRACE_OUT="$TMPDIR/reloc.csv" mame babypac \
  -rompath "$PWD/artifacts/semantic/experiments/0019-sat-accessor-swap/mame-roms" \
  -cfg_directory "$TMPDIR/cfg-reloc" -nvram_directory "$TMPDIR/nvram-reloc" \
  -wavwrite "$TMPDIR/reloc.wav" "${common_args[@]}" >"$TMPDIR/reloc.log" 2>&1
```

---

## 8. Temporary evidence paths (outside repository)

Original Prompt 0021 temporary evidence directory created at `/tmp/bpdx-0021-audio.0oZHBo/`:

- `control-roms/babypac.zip`
- `orig.wav`, `ctrl.wav`, `reloc.wav` (19,864,364 bytes each; SHA-256 `bf482a113b5df5730a011839589c3c75dfd3cba8aed49372766ff0d5ca9bd983`)
- `orig.csv`, `ctrl.csv`, `reloc.csv` (242,355 bytes each; SHA-256 `7bbe30db2d3c284a3755e8da30c6ca93bbe708ba10d131be78f5ca79cb7d6df3`)
- `orig2.wav`, `reloc2.wav` (20,505,644 bytes each; SHA-256 `9175b89a92d77319974aaef62e36269b38fe3c3a518b26dfa557c2cdbadd2ca0`)
- `orig_snd2.csv`, `reloc_snd2.csv` (13,682 bytes each; SHA-256 `b203e7dcad7bd39c66878d3ff5f937dace4e966f639ab74355e82176e034d114`)
- `nvram-orig/babypac/nvram`, `nvram-reloc/babypac/nvram` (512 bytes each; SHA-256 `fdd88a5720c385f392d8f5bdd562a8e4ef67fdbf7f3a3425f895aa2007a0634e`)
- `sound_trace.lua`, `sound_trace_fixed.lua`, `test.lua`, `vidiot_orig.bin`, `vidiot_orig.asm`, `verbose-orig.log`, `orig*.log`, `ctrl.log`, `reloc*.log`

---

## 9. Verified facts vs. unresolved hypotheses & next steps for Cody

### Verified facts

1. No ROM corruption exists in `891-12-u29.764`, `891-u2.732`, `891-u6.732`, or Vidiot U9/U11/U12; all 214 changes in U10 are strictly accounted for.
2. `$A000` is read only by the `$E032-$E06D` checksum test; no alternate branch or pointer misses exist for `$BC5B-$BC6E`.
3. Packaging format differences (`Defl:N` / `1980-01-01` vs TorrentZip) do not alter MAME WAV or RAM execution.
4. Across all 12,600 tested frames (including Coin, Start, movement, death, respawn, Rebounds, energizer outlanes, and Sound Test), MAME's emulated audio mixer output (`-wavwrite`), PIA U7B writes, and MC6803 Port 1 DAC writes are byte-identical between original and relocated ROMs.

### Hypotheses (unproven; live audio problem remains unresolved)

1. **Host WSLg / interactive MAME runtime behavior**: Because `run.sh` launches interactive `-window -skip_gameinfo` with `-sound auto`, `-audio_latency 2`, `-throttle`, and `-video opengl` without isolating `~/.mame`, live audio distortion on Tighe's machine could stem from host audio buffering/WSLg interaction, pre-existing `$HOME/.mame` config/NVRAM, or timing side effects around MAME's interactive `WRONG CHECKSUMS` prompt—even when MAME's internal DAC mixer stream is identical.
2. **Unexercised game states**: Gameplay scenarios beyond the 6,400-frame scripts (clearing a maze, frightened-ghost eating, pinball-to-video return) were not run, though no static mechanism was found by which `$A000` or `$BC5B-$BC6E` could affect them.

### Recommended next steps for Cody

1. Ask Tighe to run both `./tools/mame/run.sh` (original) and `BPDX_ROMPATH=... ./tools/mame/run.sh` (relocated) live with explicit isolated `-cfg_directory`, `-nvram_directory`, and `-wavwrite` flags during the exact manual gameplay where Tighe hears messed up audio, then hash and compare the two recorded WAV files.
2. Inspect `$HOME/.mame/` on Tighe's interactive host environment for any pre-existing `babypac.cfg`, `babypac.ini`, or `nvram/babypac/nvram`.
3. If the live `-wavwrite` files match bit-for-bit while live speakers sound broken, test explicit audio/video drivers via `./tools/mame/run.sh` pass-through flags (e.g., `-sound pulseaudio` vs `-sound pipewire`, higher `-audio_latency`, or `-video soft`). If the live `-wavwrite` files diverge, capture the exact frame/input sequence (`-record`) and trace `$2002` / MC6803 Port 1 using persistent Lua tap handles (`_G.bpdx_taps`).
