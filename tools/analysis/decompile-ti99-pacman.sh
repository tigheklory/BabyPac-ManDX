#!/usr/bin/env bash
# Deterministic Ghidra decompile of TI-99/4A Pac-Man (research; docs/design/TI99_PACMAN_GHOST_EYES.md).
# No AI: Ghidra's own analysis with a generated TMS9900 processor (tools/ghidra/tms9900), seeds
# from MAME's unidasm (tools/analysis/ti99_seeds.py), and a check of Ghidra's listing against
# unidasm. Input: roms/Pac-Man.rpk (the owner's cartridge image; never committed).
# Output: artifacts/ghidra/ti99-pacman/bank0|bank1/{functions/*.c,listing.tsv}, check.txt.
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
rpk=${1:-$root/roms/Pac-Man.rpk}
out=${TI99_DECOMP_OUT:-$root/artifacts/ghidra/ti99-pacman}
ghidra=${GHIDRA_INSTALL_DIR:-$(ls -d "$HOME"/tools/ghidra_*_PUBLIC | head -1)}
export JAVA_HOME=${JAVA_HOME:-$(ls -d "$HOME"/tools/jdk-* | head -1)}
export PATH="$JAVA_HOME/bin:$PATH"
export XDG_CONFIG_HOME="$root/.ghidra/config" XDG_CACHE_HOME="$root/.ghidra/cache"
version=$(sed -n 's/^application.version=//p' "$ghidra/Ghidra/application.properties")
ext="$XDG_CONFIG_HOME/ghidra/$(basename "$ghidra")/Extensions/TMS9900"
project_dir="$root/.ghidra/projects"
project=ti99_pacman
mkdir -p "$out/logs" "$project_dir"

python3 "$root/tools/ghidra/tms9900/make_tms9900_sleigh.py" "$ext"
cat >"$ext/extension.properties" <<PROPS
name=TMS9900
description=Generated TMS9900 processor (BabyPac-ManDX research)
author=BabyPac-ManDX
createdOn=generated
version=$version
PROPS
"$ghidra/support/sleigh" "$ext/data/languages/TMS9900.slaspec" >"$out/logs/sleigh.log" 2>&1

python3 "$root/tools/analysis/ti99_seeds.py" "$rpk" "$out/input"
rm -rf "$project_dir/$project.gpr" "$project_dir/$project.rep"
for n in 0 1; do
    mkdir -p "$out/bank$n"
    "$ghidra/support/analyzeHeadless" "$project_dir" "$project" \
        -import "$out/input/bank$n.bin" -loader BinaryLoader -loader-baseAddr 0x6000 \
        -processor TMS9900:BE:16:default -cspec default \
        -scriptPath "$root/tools/ghidra" \
        -preScript SeedTI99.java "$out/input/bank${n}_seeds.tsv" \
        -postScript FixTI99Flow.java "$out/input/bank${n}_seeds.tsv" \
        -postScript ExportTI99.java "$out/bank$n" \
        -log "$out/logs/headless-bank$n.log" >"$out/logs/console-bank$n.log" 2>&1
    grep -E "FixTI99Flow:|ExportTI99:" "$out/logs/console-bank$n.log" | sed "s/^/bank $n: /"
done
python3 "$root/tools/analysis/check_ti99_listing.py" "$out" | tee "$out/check.txt"
sha256sum "$rpk" "$out"/input/bank*.bin >"$out/input_sha256.txt"
