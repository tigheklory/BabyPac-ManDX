#!/usr/bin/env bash
set -euo pipefail
if [[ $# -ne 2 ]]; then
    echo "usage: $0 SOURCE.asm OUTPUT.bin" >&2
    exit 2
fi
if ! command -v crasm >/dev/null 2>&1; then
    echo "crasm is required (Debian package: crasm); MC6803 build unavailable." >&2
    exit 3
fi
mkdir -p "$(dirname "$2")"
crasm -o "$2" "$1"
