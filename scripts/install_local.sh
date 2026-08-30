#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

APP_NAME="linux-game-cosmetics-hub"
BIN_DIR="${HOME}/.local/bin"
APP_DIR="${HOME}/.local/share/applications"
ICON_DIR="${HOME}/.local/share/icons/hicolor/scalable/apps"
CFG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/${APP_NAME}"

mkdir -p "$BIN_DIR" "$APP_DIR" "$ICON_DIR" "$CFG_DIR"

if [ ! -f "${CFG_DIR}/games.toml" ]; then
  cp "${ROOT}/config/games.example.toml" "${CFG_DIR}/games.toml"
  echo "Created config: ${CFG_DIR}/games.toml"
else
  echo "Config exists: ${CFG_DIR}/games.toml"
fi

mkdir -p "${CFG_DIR}/assets/games"

cat > "${BIN_DIR}/${APP_NAME}" <<EOF
#!/usr/bin/env bash
set -euo pipefail
export PYTHONPATH="${ROOT}/src\${PYTHONPATH:+:\$PYTHONPATH}"
exec python3 -m cosmetic_hub --config "${CFG_DIR}/games.toml" "\$@"
EOF
chmod +x "${BIN_DIR}/${APP_NAME}"
echo "Installed launcher: ${BIN_DIR}/${APP_NAME}"

cp "${ROOT}/packaging/${APP_NAME}.desktop" "${APP_DIR}/${APP_NAME}.desktop"
echo "Installed desktop entry: ${APP_DIR}/${APP_NAME}.desktop"

cp "${ROOT}/assets/styles/app-icon.svg" "${ICON_DIR}/${APP_NAME}.svg"
echo "Installed icon: ${ICON_DIR}/${APP_NAME}.svg"

echo
echo "Next:"
echo "1) Ensure ${HOME}/.local/bin is on your PATH (log out/in if needed)."
echo "2) Open Cinnamon menu and search: Linux Game Cosmetics Hub"

