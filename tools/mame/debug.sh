#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
exec "$mame_bin" "$set_name" -rompath "$rompath" -window -skip_gameinfo -debug "$@"
