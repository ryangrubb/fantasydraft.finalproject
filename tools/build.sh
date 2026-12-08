#!/usr/bin/env bash
# Builds the game. Output: $BK_OUT (default published/ball-knowledge.html).
# $BK_EXTRA_DATA, if set, is an extra directory or file passed to tweego as a source.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT="${BK_OUT:-published/ball-knowledge.html}"
mkdir -p src/data "$(dirname "$OUT")"
extra=()
[ -n "${BK_EXTRA_DATA:-}" ] && extra+=("$BK_EXTRA_DATA")
TWEEGO_PATH=tools/vendor/tweego/storyformats tools/vendor/tweego/tweego \
  -o "$OUT" src/story src/engine src/ui src/data ${extra[@]+"${extra[@]}"}
