#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
"$mame_bin" -rompath "$rompath" -verifyroms babypac babypac2
