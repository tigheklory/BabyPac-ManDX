#!/usr/bin/env bash
set -euo pipefail

pipeline_start_ns=$(date +%s%N)
project_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
output_dir=${BPDX_VIDIOT_DECOMP_OUT:-$project_root/artifacts/ghidra/vidiot-set1}
project_dir=${BPDX_GHIDRA_PROJECT_DIR:-$project_root/.ghidra/projects}
project_name=${BPDX_GHIDRA_PROJECT_NAME:-baby_pacman_dx_vidiot_set1_mapped}
program_name=video_8000.bin
workers=${BPDX_GHIDRA_WORKERS:-$(nproc)}
control_flow_version=1

find_ghidra() {
    if [[ -n "${GHIDRA_INSTALL_DIR:-}" && -x "$GHIDRA_INSTALL_DIR/support/analyzeHeadless" ]]; then
        printf '%s\n' "$GHIDRA_INSTALL_DIR"
        return
    fi
    local candidate
    for candidate in "$HOME"/tools/ghidra_*_PUBLIC; do
        if [[ -x "$candidate/support/analyzeHeadless" ]]; then
            printf '%s\n' "$candidate"
            return
        fi
    done
    return 1
}

find_java_home() {
    if [[ -n "${JAVA_HOME:-}" && -x "$JAVA_HOME/bin/java" ]]; then
        printf '%s\n' "$JAVA_HOME"
        return
    fi
    if command -v java >/dev/null 2>&1; then
        dirname "$(dirname "$(readlink -f "$(command -v java)")")"
        return
    fi
    local candidate
    for candidate in "$HOME"/tools/jdk-*; do
        if [[ -x "$candidate/bin/java" ]]; then
            printf '%s\n' "$candidate"
            return
        fi
    done
    return 1
}

ghidra_home=$(find_ghidra) || {
    echo "Ghidra not found; set GHIDRA_INSTALL_DIR." >&2
    exit 3
}
java_home=$(find_java_home) || {
    echo "Java not found; set JAVA_HOME." >&2
    exit 3
}
f9dasm=${BPDX_F9DASM:-}
if [[ -z "$f9dasm" ]]; then
    for candidate in "$project_root"/.tools/f9dasm-*/bin/f9dasm; do
        if [[ -x "$candidate" ]]; then
            f9dasm=$candidate
            break
        fi
    done
fi
if [[ -z "$f9dasm" || ! -x "$f9dasm" ]]; then
    echo "F9DASM not found; set BPDX_F9DASM." >&2
    exit 3
fi

mkdir -p "$output_dir/functions" "$output_dir/reference" "$output_dir/logs"
mkdir -p "$project_dir" "$project_root/.ghidra/config" "$project_root/.ghidra/cache"
scratch=$(mktemp -d "${TMPDIR:-/tmp}/bpdx-vidiot-decompile.XXXXXX")
trap 'rm -rf "$scratch"' EXIT

python3 "$project_root/tools/analysis/prepare_protocol_disassembly.py" \
    --archive "$project_root/roms/babypac.zip" --output "$scratch/prepared"

"$f9dasm" -offset 8000 \
    -info "$project_root/disassembly/vidiot/babypac_set1_protocol.info" \
    -out "$output_dir/reference/vidiot_f9dasm.asm" \
    "$scratch/prepared/video_8000.bin" \
    >"$output_dir/logs/f9dasm.log" 2>&1

grep -E ';(8091|8123|8502|8A3A|8A52|A01F|A120):' \
    "$output_dir/reference/vidiot_f9dasm.asm" \
    >"$output_dir/reference/f9dasm_spot_checks.txt"

mode=cold-import
operation=(
    -import "$scratch/prepared/video_8000.bin"
    -loader BinaryLoader
    -loader-baseAddr 0x8000
    -processor 6809:BE:16:default
    -cspec default
)
previous_count=
if [[ -f "$project_dir/$project_name.gpr" ]]; then
    mode=incremental-process
    operation=(-process "$program_name")
    if [[ -f "$output_dir/stats.json" ]]; then
        previous_count=$(sed -n 's/.*"functions_discovered": \([0-9][0-9]*\).*/\1/p' \
            "$output_dir/stats.json")
    fi
fi
if [[ ! -f "$output_dir/control_flow_version.txt" ]] ||
        [[ $(tr -d '\r\n' <"$output_dir/control_flow_version.txt") != "$control_flow_version" ]]; then
    previous_count=
fi

find "$output_dir" -maxdepth 1 -type f -name 'stats-pass*.json' -delete
printf 'pass\tmode\tfunctions\tanalysis_seconds\texport_seconds\n' \
    >"$output_dir/passes.tsv"

max_passes=${BPDX_GHIDRA_MAX_PASSES:-4}
stable=false
for ((pass = 1; pass <= max_passes; pass++)); do
    timer_file=$output_dir/logs/analysis-timer-pass$pass.txt
    headless_log=$output_dir/logs/headless-pass$pass.log
    script_log=$output_dir/logs/scripts-pass$pass.log
    console_log=$output_dir/logs/console-pass$pass.log

    set +e
    XDG_CONFIG_HOME="$project_root/.ghidra/config" \
    XDG_CACHE_HOME="$project_root/.ghidra/cache" \
    JAVA_HOME="$java_home" \
    "$ghidra_home/support/analyzeHeadless" "$project_dir" "$project_name" \
        "${operation[@]}" \
        -scriptPath "$project_root/tools/ghidra" \
        -preScript SeedVidiot.java \
            "$project_root/analysis/ghidra/vidiot_set1_symbols.tsv" "$timer_file" \
        -postScript CorrectVidiotControlFlow.java \
            "$project_root/analysis/ghidra/vidiot_control_flow.tsv" "$output_dir" \
        -postScript ExportVidiot.java "$output_dir" "$timer_file" "$mode" "$workers" \
        -analysisTimeoutPerFile 900 \
        -max-cpu "$workers" \
        -scriptlog "$script_log" \
        -log "$headless_log" \
        >"$console_log" 2>&1
    status=$?
    set -e
    cat "$console_log"
    if [[ $status -ne 0 || ! -f "$output_dir/stats.json" ]]; then
        echo "Ghidra headless analysis pass $pass failed with status $status." >&2
        if [[ $status -ne 0 ]]; then
            exit "$status"
        fi
        exit 1
    fi

    cp "$output_dir/stats.json" "$output_dir/stats-pass$pass.json"
    current_count=$(sed -n 's/.*"functions_discovered": \([0-9][0-9]*\).*/\1/p' \
        "$output_dir/stats.json")
    analysis_seconds=$(sed -n 's/.*"analysis_seconds": \([0-9.][0-9.]*\).*/\1/p' \
        "$output_dir/stats.json")
    export_seconds=$(sed -n 's/.*"export_seconds": \([0-9.][0-9.]*\).*/\1/p' \
        "$output_dir/stats.json")
    printf '%d\t%s\t%s\t%s\t%s\n' "$pass" "$mode" "$current_count" \
        "$analysis_seconds" "$export_seconds" >>"$output_dir/passes.tsv"

    if [[ -n "$previous_count" && "$current_count" == "$previous_count" ]]; then
        stable=true
        break
    fi
    previous_count=$current_count
    mode=incremental-process
    operation=(-process "$program_name")
done

if [[ "$stable" != true ]]; then
    echo "Function discovery did not stabilize after $max_passes passes." >&2
    exit 4
fi

end_ns=$(date +%s%N)
elapsed_ms=$(((end_ns - pipeline_start_ns) / 1000000))
printf '%d.%03d\n' "$((elapsed_ms / 1000))" "$((elapsed_ms % 1000))" \
    >"$output_dir/pipeline_seconds.txt"

archive_hash=$(sha256sum "$project_root/roms/babypac.zip" | cut -d ' ' -f 1)
vidiot_hash=$(sha256sum "$scratch/prepared/video_8000.bin" | cut -d ' ' -f 1)
printf 'archive_sha256=%s\nvidiot_image_sha256=%s\n' "$archive_hash" "$vidiot_hash" \
    >"$output_dir/input_sha256.txt"

echo
echo "Generated Vidiot decompilation artifacts: $output_dir"
cat "$output_dir/stats.json"
echo "pipeline_seconds=$(cat "$output_dir/pipeline_seconds.txt")"
