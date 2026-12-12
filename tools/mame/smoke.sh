#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
out=${BPDX_SMOKE_DIR:-$root/builds/smoke}
mkdir -p "$out"
exec "$mame_bin" "$set_name" -rompath "$rompath" -video none -sound none \
    -skip_gameinfo -nothrottle -seconds_to_run 5 -snapshot_directory "$out" "$@"
