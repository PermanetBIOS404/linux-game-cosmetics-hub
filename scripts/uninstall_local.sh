#!/usr/bin/env bash
set -euo pipefail

APP_NAME="linux-game-cosmetics-hub"

rm -f "${HOME}/.local/bin/${APP_NAME}" || true
rm -f "${HOME}/.local/share/applications/${APP_NAME}.desktop" || true
rm -f "${HOME}/.local/share/icons/hicolor/scalable/apps/${APP_NAME}.svg" || true

echo "Removed user-local launcher, desktop entry, and icon."
echo "Config preserved at: ${XDG_CONFIG_HOME:-$HOME/.config}/${APP_NAME}/games.toml"

