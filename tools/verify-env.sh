#!/usr/bin/env bash
set -u
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
status=0

resolve_tool() {
    local name=$1
    local local_path=${2:-}
    if command -v "$name" >/dev/null 2>&1; then
        command -v "$name"
    elif [[ -n "$local_path" && -x "$root/$local_path" ]]; then
        printf '%s\n' "$root/$local_path"
    else
        return 1
    fi
}

check() {
    local name=$1
    local local_path=${2:-}
    local path
    if path=$(resolve_tool "$name" "$local_path"); then
        printf 'OK       %-12s %s\n' "$name" "$path"
    else
        printf 'MISSING  %-12s\n' "$name"
        status=1
    fi
}

echo "Baby Pac-Man DX environment"
check git
check python3
check make
check gcc
check zip
check mame
check lwasm .tools/lwtools-4.25/bin/lwasm
check lwlink .tools/lwtools-4.25/bin/lwlink
check gh .tools/gh-2.107.0/bin/gh
check lua
check java
check ghidraRun
check crasm

echo
echo "Versions available now"
git --version 2>/dev/null || true
python3 --version 2>/dev/null || true
mame -version 2>/dev/null || true
"$root/.tools/lwtools-4.25/bin/lwasm" --version 2>/dev/null || true
"$root/.tools/gh-2.107.0/bin/gh" --version 2>/dev/null | sed -n '1p' || true

exit "$status"
