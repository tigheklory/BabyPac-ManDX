#!/usr/bin/env bash
set -euo pipefail
if [[ $# -lt 3 ]]; then
    echo "usage: $0 OUTPUT.zip INPUT_DIR FILE [FILE ...]" >&2
    exit 2
fi
output=$(realpath -m "$1")
input=$(realpath -m "$2")
shift 2
[[ "$output" == *.zip ]] || { echo "output must end in .zip" >&2; exit 2; }
mkdir -p "$(dirname "$output")"
(
    cd "$input"
    zip -X "$output" "$@"
)
