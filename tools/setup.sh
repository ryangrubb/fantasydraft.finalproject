#!/usr/bin/env bash
# Downloads Tweego and SugarCube into tools/vendor/. Idempotent.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TWEEGO_VER=2.1.1
SUGARCUBE_VER=2.37.3
DIR="$ROOT/tools/vendor/tweego"
FMT="$DIR/storyformats/sugarcube-2"

if [ ! -x "$DIR/tweego" ]; then
  tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
  curl -fsSL -o "$tmp/tweego.zip" "https://github.com/tmedwards/tweego/releases/download/v${TWEEGO_VER}/tweego-${TWEEGO_VER}-linux-x64.zip"
  mkdir -p "$DIR"
  unzip -q -o "$tmp/tweego.zip" -d "$DIR"
  chmod +x "$DIR/tweego"
fi

if ! grep -q "SugarCube v${SUGARCUBE_VER}" "$FMT/format.js" 2>/dev/null; then
  tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
  curl -fsSL -o "$tmp/sc.zip" "https://github.com/tmedwards/sugarcube-2/releases/download/v${SUGARCUBE_VER}/sugarcube-${SUGARCUBE_VER}-for-twine-2.1-local.zip"
  rm -rf "$FMT"   # replace the older SugarCube bundled with Tweego
  mkdir -p "$DIR/storyformats"
  unzip -q -o "$tmp/sc.zip" -d "$DIR/storyformats"
fi
echo "setup ok: tweego ${TWEEGO_VER}, SugarCube ${SUGARCUBE_VER}"
