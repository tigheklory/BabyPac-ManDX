#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
mame_bin=${MAME_BIN:-$(command -v mame || true)}
if [[ -z "$mame_bin" ]]; then
    echo "MAME not found; set MAME_BIN." >&2
    exit 3
fi
rompath=${BPDX_ROMPATH:-$root/roms/original}
set_name=${BPDX_SET:-babypac}
