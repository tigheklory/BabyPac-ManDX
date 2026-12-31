#!/usr/bin/env bash
# Record a play session of a Baby Pac-Man DX build in MAME, with the DX Sound 1.1 Pac-Man
# sound ROM (U29), and make a vertical video for YouTube Shorts.
#
# 1. Builds U29 from your own ROMs with tools/sound/make_sound_rom.py (the Pac-Man version,
#    not the hybrid) onto the build's babypac.zip. Only U29 changes.
# 2. Runs MAME normally (you play; close the window or press Esc to stop). MAME's -aviwrite
#    keeps every emulated frame: 216x280 portrait, 59.92 frames/s, with sound.
# 3. Makes short.mp4: each pixel scaled 5x with no smoothing (1080x1400), centred on a black
#    1080x1920 (9:16) frame; H.264 + AAC; sound levelled to about -14 LUFS (YouTube's level).
#
# Each session gets a new folder, never reused: artifacts/recordings/short_<build>_<time>/
#
# Usage:
#   record_short.sh [--build NAME] [--pacman ZIP] [--from SEC] [--to SEC] [MAME arguments...]
#   record_short.sh --recut FOLDER [--from SEC] [--to SEC]
#     --build   default dx-color-build-01_2026-12-31_1024 (XOR bitmap eyes, DX font, maze 3 house white)
#     --pacman  your Pac-Man set with its sound PROM (default roms/puckman.zip)
#     --from/--to  keep only this part of the recording, in seconds (e.g. skip the self-test).
#     --recut   make another cut from an earlier session's raw.avi without playing again.
# Shorts may be up to 3 minutes; the script warns when a cut is longer.
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
build=dx-color-build-01_2026-12-31_1024
pacman=$root/roms/puckman.zip
from=""
to=""
recut=""
while [[ $# -gt 0 ]]; do
    case $1 in
        --build) build=$2; shift 2 ;;
        --pacman) pacman=$2; shift 2 ;;
        --from) from=$2; shift 2 ;;
        --to) to=$2; shift 2 ;;
        --recut) recut=$2; shift 2 ;;
        *) break ;;
    esac
done
command -v ffmpeg >/dev/null || { echo "ffmpeg not found." >&2; exit 3; }

make_short() {   # $1 folder (holds raw.avi)
    local dir=$1 name=short trim=()
    [[ -n $from ]] && { trim+=(-ss "$from"); name+="_from${from}"; }
    [[ -n $to ]] && { trim+=(-to "$to"); name+="_to${to}"; }
    local mp4=$dir/$name.mp4 n=1
    while [[ -e $mp4 ]]; do n=$((n + 1)); mp4=$dir/${name}_$n.mp4; done   # never overwrite
    echo "Making $mp4"
    ffmpeg -hide_banner -loglevel error -i "$dir/raw.avi" "${trim[@]}" \
        -vf "scale=1080:1400:flags=neighbor,pad=1080:1920:0:260:black,setsar=1" \
        -c:v libx264 -preset slow -crf 14 -pix_fmt yuv420p -profile:v high \
        -af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 256k \
        -movflags +faststart "$mp4"
    local secs
    secs=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$mp4")
    echo "short=$(basename "$mp4") seconds=$secs from=${from:-start} to=${to:-end}" >> "$dir/launch.txt"
    printf 'Done: %s (%.1f s)\n' "$mp4" "$secs"
    if awk -v s="$secs" 'BEGIN { exit !(s > 180) }'; then
        echo "Note: longer than 3 minutes, the Shorts limit. Recut with --from/--to:" >&2
        echo "  $0 --recut $dir --from SEC --to SEC" >&2
    fi
}

if [[ -n $recut ]]; then
    [[ -s $recut/raw.avi ]] || { echo "No raw.avi in $recut." >&2; exit 4; }
    make_short "$recut"
    exit 0
fi

mame_bin=${MAME_BIN:-$(command -v mame || true)}
[[ -n $mame_bin ]] || { echo "MAME not found; set MAME_BIN." >&2; exit 3; }
src=$root/artifacts/semantic/experiments/$build/mame-roms/babypac.zip
[[ -f $src ]] || { echo "Missing $src (apply patches/$build/ or rebuild it)." >&2; exit 4; }
[[ -f $pacman ]] || { echo "Missing $pacman (your Pac-Man set with its sound PROM)." >&2; exit 4; }

base=${BPDX_RECORD_ROOT:-$root/artifacts/recordings}/short_${build}_$(date +%Y-%m-%d_%H%M%S)
out=$base
n=1
mkdir -p "$(dirname "$base")"
while ! mkdir "$out" 2>/dev/null; do n=$((n + 1)); out=${base}_$n; done

python3 "$root/tools/sound/make_sound_rom.py" "$src" "$pacman" "$out/mame-roms"
{
    echo "build=$build"
    echo "build_rom_sha256=$(sha256sum "$src" | cut -d' ' -f1)"
    echo "sound=DX Sound 1.1, Pac-Man version (tools/sound/make_sound_rom.py)"
    echo "u29_sha256=$(sha256sum "$out/mame-roms/891-12-u29.764" | cut -d' ' -f1)"
    echo "mame=$("$mame_bin" -version)"
    echo "repository_commit=$(git -C "$root" rev-parse HEAD 2>/dev/null || echo unknown)"
    echo "started_local=$(date '+%Y-%m-%d %H:%M:%S %Z')"
} > "$out/launch.txt"

echo "Recording $build with Pac-Man sounds to $out/raw.avi"
echo "Recording starts at power-on (self-test included). Close the window or press Esc to stop."
status=0
"$mame_bin" babypac -rompath "$out/mame-roms" -window -skip_gameinfo \
    -snapshot_directory "$out" -aviwrite raw.avi "$@" || status=$?
echo "ended_local=$(date '+%Y-%m-%d %H:%M:%S %Z') mame_exit=$status" >> "$out/launch.txt"
[[ -s $out/raw.avi ]] || { echo "MAME exited ($status) without writing raw.avi." >&2; exit 5; }

make_short "$out"
echo "To cut a different part:  $0 --recut $out --from SEC --to SEC"
exit "$status"
