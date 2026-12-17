#!/usr/bin/env bash
# Prompt 0034: play a Namco AI build normally in MAME while tools/mame/namco_live_trace.lua
# records what the ghost AI actually does. Normal window, speed, sound and controls; nothing
# is automated. Each session gets its own folder, never reused:
#   artifacts/diagnostics/namco-live/<build>_<YYYY-MM-DD_HHMMSS>[_N]/
# Keys during play: U = mark something odd (trace marker + screenshot),
#                   \ = show/hide the text overlay (off at start).
# Usage: play_namco_diagnostic.sh [--build NAME] [MAME arguments...]
# Default build: namco-ai-build-01_2026-12-17_1008, the one Tighe first traced.
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
build=namco-ai-build-01_2026-12-17_1008
if [[ "${1:-}" == --build ]]; then
    build=$2
    shift 2
fi
rompath=$root/artifacts/semantic/experiments/$build/mame-roms
mame_bin=${MAME_BIN:-$(command -v mame || true)}

if [[ -z "$mame_bin" ]]; then echo "MAME not found; set MAME_BIN." >&2; exit 3; fi
version=$("$mame_bin" -version | cut -d' ' -f1)
if [[ "$version" != 0.276 ]]; then echo "Expected MAME 0.276, found $version." >&2; exit 3; fi
# Recorded archive hash and the build's ghost slots; also checks the traced addresses.
info=$(python3 "$root/tools/ai/namco_build_info.py" "$build")
expected=$(sed -n 1p <<< "$info")
names=$(sed -n 2p <<< "$info")
if [[ ! -f "$rompath/babypac.zip" ]]; then
    echo "Missing $rompath/babypac.zip." >&2
    echo "Apply patches/$build/ to your original babypac.zip (see patches/README.md) or rebuild it." >&2
    exit 4
fi
actual=$(sha256sum "$rompath/babypac.zip" | cut -d' ' -f1)
if [[ "$actual" != "$expected" ]]; then
    echo "babypac.zip is not $build (SHA-256 $actual, expected $expected)." >&2
    exit 4
fi

base=${BPDX_TRACE_ROOT:-$root/artifacts/diagnostics/namco-live}/${build}_$(date +%Y-%m-%d_%H%M%S)
trace=$base
n=1
mkdir -p "$(dirname "$base")"
while ! mkdir "$trace" 2>/dev/null; do   # never reuse an earlier session's folder
    n=$((n + 1))
    trace=${base}_$n
done
mkdir "$trace/snap"
{
    echo "build=$build"
    echo "rom_sha256=$actual"
    echo "ghost_slots=$names"
    echo "mame=$("$mame_bin" -version)"
    echo "repository_commit=$(git -C "$root" rev-parse HEAD 2>/dev/null || echo unknown)"
    echo "started_local=$(date '+%Y-%m-%d %H:%M:%S %Z')"
} > "$trace/launch.txt"

echo "Build: $build (ghost slots 0-3: $names)"
echo "Trace folder: $trace"
echo "Keys: U = mark something odd (with screenshot)   \\ = overlay on/off (starts off)"
echo "Close the MAME window (or press Esc) when you are done."
status=0
BPDX_TRACE_DIR=$trace BPDX_BUILD=$build BPDX_ROM_SHA256=$actual BPDX_GHOST_NAMES=$names \
    "$mame_bin" babypac -rompath "$rompath" -window -skip_gameinfo \
    -snapshot_directory "$trace/snap" \
    -autoboot_script "$root/tools/mame/namco_live_trace.lua" "$@" || status=$?
echo "ended_local=$(date '+%Y-%m-%d %H:%M:%S %Z') mame_exit=$status" >> "$trace/launch.txt"
echo "MAME exited ($status). Trace saved in: $trace"
echo "Analyse it with: python3 $root/tools/ai/analyze_namco_trace.py \"$trace\""
exit "$status"
