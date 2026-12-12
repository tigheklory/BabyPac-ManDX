#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)

if [[ -f "$root/.git/HEAD" ]]; then
    exec git -C "$root" "$@"
fi

if [[ -f "$root/.git-local/HEAD" ]]; then
    exec git --git-dir="$root/.git-local" --work-tree="$root" "$@"
fi

echo "No usable Git metadata found." >&2
exit 2
