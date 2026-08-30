#!/usr/bin/env bash
set -euo pipefail

APP_NAME="linux-game-cosmetics-hub"
CFG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/${APP_NAME}"
TARGET="${CFG_DIR}/games.toml"

if [ $# -ne 1 ]; then
  echo "Usage: $0 <config.toml>"
  echo "Example: $0 ${CFG_DIR}/games.curated.toml"
  exit 2
fi

SRC="$1"
SRC_ABS="$(python3 -c 'import os,sys; print(os.path.abspath(sys.argv[1]))' "$SRC")"
mkdir -p "$CFG_DIR"

if [ ! -f "$SRC_ABS" ]; then
  echo "Config not found: $SRC_ABS"
  exit 1
fi

if [ -f "$TARGET" ]; then
  TS="$(date +%Y%m%d_%H%M%S)"
  BK="${TARGET}.bak_${TS}"
  cp "$TARGET" "$BK"
  echo "Backed up existing games.toml to: $BK"
fi

cp "$SRC_ABS" "$TARGET"
echo "Activated config:"
echo "- source: $SRC_ABS"
echo "- target: $TARGET"

