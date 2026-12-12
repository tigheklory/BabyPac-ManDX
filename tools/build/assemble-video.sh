#!/usr/bin/env bash
set -euo pipefail
if [[ $# -ne 2 ]]; then
    echo "usage: $0 SOURCE.asm OUTPUT.bin" >&2
    exit 2
fi
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
lwasm=${LWASM:-$root/.tools/lwtools-4.25/bin/lwasm}
[[ -x "$lwasm" ]] || lwasm=$(command -v lwasm)
mkdir -p "$(dirname "$2")"
"$lwasm" --6809 --format=raw --output="$2" --list="${2%.*}.lst" "$1"
