#!/usr/bin/env bash
# Record a normal MAME play session of a Baby Pac-Man DX build at the original resolution.
# MAME's own -aviwrite records every emulated frame exactly as the TMS9928A drew it:
# 216x280 (the 280x216 screen turned portrait), 59.92 frames/s, uncompressed RGB, with
# 48 kHz stereo sound. Nothing is scaled, filtered or automated; you play normally.
# After MAME closes, a lossless copy (H.264 RGB, quality 0, FLAC sound) is made and checked
# frame-for-frame against the raw AVI. Each session gets a new folder, never reused:
#   artifacts/recordings/<build>_<YYYY-MM-DD_HHMMSS>[_N]/
# Usage: record_gameplay.sh [--build NAME] [--drop-raw] [MAME arguments...]
#   --drop-raw  delete the large raw AVI once the lossless copy is proven identical.
# Default build: namco-ai-build-04_2026-12-17_1525 (the one burned to EPROM).
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
build=namco-ai-build-04_2026-12-17_1525
drop_raw=0
while [[ $# -gt 0 ]]; do
    case $1 in
        --build) build=$2; shift 2 ;;
        --drop-raw) drop_raw=1; shift ;;
        *) break ;;
    esac
done
rompath=$root/artifacts/semantic/experiments/$build/mame-roms
mame_bin=${MAME_BIN:-$(command -v mame || true)}

if [[ -z "$mame_bin" ]]; then echo "MAME not found; set MAME_BIN." >&2; exit 3; fi
if [[ ! -f "$rompath/babypac.zip" ]]; then
    echo "Missing $rompath/babypac.zip." >&2
    echo "Apply patches/$build/ to your original babypac.zip (see patches/README.md) or rebuild it." >&2
    exit 4
fi
actual=$(sha256sum "$rompath/babypac.zip" | cut -d' ' -f1)
# For Namco AI builds, refuse an archive that is not the recorded build.
if [[ $build == namco-ai-build-* ]]; then
    expected=$(python3 "$root/tools/ai/namco_build_info.py" "$build" | sed -n 1p)
    if [[ "$actual" != "$expected" ]]; then
        echo "babypac.zip is not $build (SHA-256 $actual, expected $expected)." >&2
        exit 4
    fi
fi

base=${BPDX_RECORD_ROOT:-$root/artifacts/recordings}/${build}_$(date +%Y-%m-%d_%H%M%S)
out=$base
n=1
mkdir -p "$(dirname "$base")"
while ! mkdir "$out" 2>/dev/null; do   # never reuse an earlier session's folder
    n=$((n + 1))
    out=${base}_$n
done
{
    echo "build=$build"
    echo "rom_sha256=$actual"
    echo "mame=$("$mame_bin" -version)"
    echo "repository_commit=$(git -C "$root" rev-parse HEAD 2>/dev/null || echo unknown)"
    echo "started_local=$(date '+%Y-%m-%d %H:%M:%S %Z')"
} > "$out/launch.txt"

echo "Build: $build"
echo "Recording to: $out/gameplay.avi (216x280, every frame, with sound)"
echo "Recording starts at power-on, including the self-test. Close the window or press Esc to stop."
status=0
"$mame_bin" babypac -rompath "$rompath" -window -skip_gameinfo \
    -snapshot_directory "$out" -aviwrite gameplay.avi "$@" || status=$?
echo "ended_local=$(date '+%Y-%m-%d %H:%M:%S %Z') mame_exit=$status" >> "$out/launch.txt"

raw=$out/gameplay.avi
if [[ ! -s "$raw" ]]; then echo "MAME exited ($status) without writing $raw." >&2; exit 5; fi
if ! command -v ffmpeg >/dev/null; then
    echo "Raw recording saved: $raw (ffmpeg not found, so no lossless copy was made)."
    exit "$status"
fi

copy=$out/gameplay_lossless.mkv
echo "Making lossless copy: $copy"
ffmpeg -hide_banner -loglevel error -i "$raw" \
    -c:v libx264rgb -qp 0 -preset veryslow -c:a flac "$copy"
# Prove the copy decodes to exactly the same pixels and sound as MAME's raw AVI.
# Both decode to the same pixel layout first (the AVI is bgr24, the copy planar RGB).
frames() { ffmpeg -hide_banner -loglevel error -i "$1" -map 0:v -pix_fmt rgb24 -f framemd5 - | grep -v '^#'; }
sound() { ffmpeg -hide_banner -loglevel error -i "$1" -map 0:a -f hash -hash sha256 -; }
if [[ "$(frames "$raw" | sha256sum)" == "$(frames "$copy" | sha256sum)" \
      && "$(sound "$raw")" == "$(sound "$copy")" ]]; then
    echo "lossless_copy=identical video frames and sound" >> "$out/launch.txt"
    echo "Lossless copy verified identical to the raw AVI."
    if (( drop_raw )); then rm -- "$raw"; echo "Raw AVI removed (--drop-raw)."; fi
else
    echo "lossless_copy=MISMATCH, raw AVI kept" >> "$out/launch.txt"
    echo "Warning: the lossless copy differs from the raw AVI; keep using $raw." >&2
fi
ls -lh "$out"
exit "$status"
