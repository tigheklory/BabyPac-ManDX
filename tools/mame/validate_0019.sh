#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
output=${BPDX_0019_VALIDATION_OUT:-$root/artifacts/analysis/0019-sat-accessor-relocation}
relocated=$root/artifacts/semantic/experiments/0019-sat-accessor-swap/mame-roms
lua=$root/tools/mame/bpdx0019_relocation_validation.lua
mkdir -p "$output"
stock_nvram=$(mktemp -d "$output/stock-nvram.XXXXXX")
relocated_nvram=$(mktemp -d "$output/relocated-nvram.XXXXXX")

if [[ ! -f "$relocated/babypac.zip" ]]; then
    make -C "$root" semantic-relocation-0019
fi

BPDX_0019_TRACE_OUT="$output/stock.csv" \
    BPDX_ROMPATH="$root/roms" BPDX_SET=babypac \
    "$root/tools/mame/run.sh" -video none -sound none -nothrottle \
    -nvram_directory "$stock_nvram" \
    -autoboot_script "$lua"

BPDX_0019_TRACE_OUT="$output/relocated.csv" \
    BPDX_ROMPATH="$relocated" BPDX_SET=babypac \
    "$root/tools/mame/run.sh" -video none -sound none -nothrottle \
    -nvram_directory "$relocated_nvram" \
    -autoboot_script "$lua"

python3 "$root/tools/mame/compare_0019_traces.py" \
    "$output/stock.csv" "$output/relocated.csv" \
    --output "$output/comparison.json"
