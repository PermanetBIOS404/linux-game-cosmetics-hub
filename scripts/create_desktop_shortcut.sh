#!/usr/bin/env bash
set -euo pipefail

APP_NAME="linux-game-cosmetics-hub"
DESKTOP_DIR="${HOME}/Desktop"
SRC_DESKTOP="${HOME}/.local/share/applications/${APP_NAME}.desktop"
BIN="${HOME}/.local/bin/${APP_NAME}"

if [ ! -f "$SRC_DESKTOP" ]; then
  echo "Missing: $SRC_DESKTOP"
  echo "Run ./scripts/install_local.sh first."
  exit 1
fi

if [ ! -x "$BIN" ]; then
  echo "Missing or not executable: $BIN"
  echo "Run ./scripts/install_local.sh first."
  exit 1
fi

mkdir -p "$DESKTOP_DIR"

OUT="${DESKTOP_DIR}/Linux Game Cosmetics Hub.desktop"
cp "$SRC_DESKTOP" "$OUT"

# Ensure a stable Exec even if PATH isn’t set for desktop launchers.
if command -v sed >/dev/null 2>&1; then
  sed -i "s|^Exec=.*$|Exec=${BIN}|g" "$OUT" || true
fi

chmod +x "$OUT"

echo "Created desktop shortcut:"
echo "- $OUT"
echo
echo "If Cinnamon blocks launching it, right-click the icon and choose:"
echo "- Allow Launching"

