# Linux Game Cosmetics Hub

This README is the central planning/tracking file for this project.

## Project name
Linux Game Cosmetics Hub

## Project goal
Create a lightweight, cosmetic “game hub” for Linux Mint Cinnamon 22.3 that:
- Displays Steam + non‑Steam games in a highly personalized way
- Lets each game choose its own visual “style” (icon tile, cartridges, etc.)
- Launches games reliably without trying to be a full game manager

## Why this project exists
Steam’s library UI and traditional game launchers are functional, but not “mine”.
This project exists to provide a customizable, visual display wall that feels like a curated shelf: the focus is presentation, quick launch, and per‑game identity.

## Today’s objective (2026-03-23)
Prepare a clean v1 scaffold and design decisions so we can implement a polished, realistic first version at a healthy pace.

### What we are doing today
1. Lock the v1 technical approach (keep it simple, Mint-friendly).
2. Define a config format and minimal schema for launch targets + visuals.
3. Create a minimal UI shell that can:
   - Load config
    - Render a grid/list of games
    - Support multiple distinct visual templates (phone icon + cartridge styles)
    - Launch a Steam game and a non‑Steam target
4. Keep the codebase small and maintainable (no plugin system yet; just clean seams).

### Definition of done for today
- App can start and show a window with a game grid driven by `config/games.toml`
- Selecting a game shows details; double-click (or Launch button) launches it
- Two distinct templates render from the same config model (`phone_icon`, `gb_cartridge`)
- A third template is available (`switch_cartridge`) without changing the config model
- Adding a new game is “edit config + add assets folder” (no code changes required)

## In-scope for today
- Config-driven library (hand-editable)
- Steam launch entries (`steam://rungameid/<appid>`)
- Non‑Steam launch entries (exec path + args, or a `.desktop` file path)
- A simple main window with a grid view (and room for future sorting/filtering)
- Two style templates implemented end-to-end:
  - `phone_icon` (app-tile vibe)
  - `gb_cartridge` (cartridge vibe)
  - `switch_cartridge` (cartridge vibe)
- Per-game asset directory convention (images, optional overlays)
- Basic curation workflow (favorites + shelves) without building a full editor UI

## Out-of-scope for today
- Full Steam library import/sync (we’ll hand-enter a few entries for v1)
- Account management, achievements, playtime, cloud saves, etc.
- Drag-and-drop editing UI (nice later; not required today)
- Advanced animations, shader effects, heavy transitions
- Plugin marketplace / theme store / “app store” behavior
- Controller-first UI (possible later, but not a v1 requirement)

## Technical approach for v1
Primary goals: simple, maintainable, Linux Mint friendly.

Proposed stack:
- **Python 3 + GTK3 (PyGObject)** for a native, lightweight desktop app.
- **TOML config** for easy hand-editing (and Python `tomllib` on 3.11+).
- **GTK CSS** for styling; per-template widgets for different visual “skins”.

Why this stack:
- GTK fits Cinnamon well and keeps runtime overhead low.
- Config-driven behavior is straightforward in Python.
- GTK CSS gives enough visual flexibility for “cosmetic” styles without overbuilding.

Minimal run notes:
- Default config path is `~/.config/linux-game-cosmetics-hub/games.toml` (XDG supported via `XDG_CONFIG_HOME`).
- For repo-local dev, you can still use `config/games.toml`.
- Run `./scripts/run_dev.sh` (or `PYTHONPATH=src python3 -m cosmetic_hub --config <path>`).
- If GTK bindings are missing, install Mint/Ubuntu packages (names may vary): `python3-gi`, `gir1.2-gtk-3.0`.

“Ready to use” checklist:
- Set the active config with `./scripts/activate_config.sh ~/.config/linux-game-cosmetics-hub/games.steam.toml` (or your own TOML).
- Sync Steam art (optional) with `PYTHONPATH=src ./scripts/sync_steam_assets.py --config ~/.config/linux-game-cosmetics-hub/games.toml`.
- Launch from Cinnamon menu (“Linux Game Cosmetics Hub”) or run `linux-game-cosmetics-hub`.

Desktop integration (when you want it to “show up as an app”):
- Run `./scripts/install_local.sh` to install a user-local launcher + `.desktop` entry + icon.
- This does not system-install anything; it only writes under `~/.local/` and `~/.config/`.
- To put it on your Desktop, run `./scripts/create_desktop_shortcut.sh` (then right-click the icon → “Allow Launching” if Cinnamon prompts).

Import helpers (optional, to go faster than hand-entry):
- Steam (installed games): `PYTHONPATH=src ./scripts/import_steam.py`
  - Writes: `~/.config/linux-game-cosmetics-hub/imports/steam.generated.toml`
- Desktop entries (`.desktop` launchers): `PYTHONPATH=src ./scripts/import_desktop.py`
  - Writes: `~/.config/linux-game-cosmetics-hub/imports/desktop.generated.toml` (usually includes lots of non-games; curate hard)
- Tip: include your actual Desktop folder launchers with `--include-user-desktop` (or pass specific files via `--desktop-file`).
- Desktop games-only config (safe, doesn’t overwrite main config): `PYTHONPATH=src ./scripts/apply_desktop_games_import.py` (includes user Desktop by default)
  - Writes: `~/.config/linux-game-cosmetics-hub/games.desktop-games.toml`
- Curated Steam config (safe, doesn’t overwrite main config): `PYTHONPATH=src ./scripts/apply_steam_import.py`
  - Writes: `~/.config/linux-game-cosmetics-hub/games.steam.toml`
- Asset folder scaffolding: `PYTHONPATH=src ./scripts/scaffold_assets.py --config <config.toml> --touch`
- Steam art sync (no downloads; pulls from local Steam cache): `PYTHONPATH=src ./scripts/sync_steam_assets.py --config ~/.config/linux-game-cosmetics-hub/games.steam.toml`
  - Populates per-game `cover.jpg`, `icon.png`, and `cartridge_label.jpg` where available.
- Activate a config as the default (what the Cinnamon launcher opens): `./scripts/activate_config.sh <config.toml>`

UI controls (v1 direction):
- Single-click selects a game and shows a details pane (with Launch button).
- Double-click launches the selected game.
- Left sidebar provides “shelves” (All / Favorites / Steam / Non‑Steam).
- Tags appear as dynamic shelves when present in config.
- Right-click a game tile for quick actions (Favorite, Launch, open assets, copy id).
- `Curate` mode enables quick per-game edits (favorite/style/subtitle/tags) stored in local state, plus `Export Curated Config` to write `games.curated.toml` next to the active config.

Keyboard shortcuts:
- `Ctrl+F` focus search
- `Enter` launch selected
- `F` toggle favorite for selected
- `Ctrl+O` open selected assets folder
- `Ctrl+K` open config
- `Ctrl+Shift+S` export curated config

## Proposed folder structure
(Scaffolded now; we’ll flesh out as we implement v1.)

- `README.md` — central plan/tracker
- `pyproject.toml` — minimal project metadata
- `src/cosmetic_hub/` — application code (v1)
- `config/` — config files (`games.example.toml` committed; `games.toml` local)
- `assets/`
  - `games/<game_id>/` — per-game images/assets
  - `styles/` — shared style assets (frames, masks, etc.)
- `scripts/` — helper scripts (dev run, utilities)
- `docs/` — extra notes (only if needed; README remains primary)

## Notes about Linux Mint Cinnamon 22.3 compatibility
- Cinnamon is GTK-based; a GTK UI should feel native.
- Prefer OS packages for GTK bindings where possible:
  - Likely packages: `python3-gi`, `gir1.2-gtk-3.0` (exact names may vary).
- Launching should rely on standard mechanisms:
  - `xdg-open` for `steam://...` URIs (or direct `steam` URI handling)
  - `subprocess` for explicit executables
- Avoid GNOME-shell/Wayland-only assumptions; Cinnamon is commonly X11, sometimes Wayland.
- Desktop entry installs to `~/.local/share/applications/` (Cinnamon menu should pick it up).

## How Steam and non-Steam launch targets may be handled
V1 launch abstraction: a “launch target” with a `launch_kind` and small per-kind payload.

Planned kinds:
- `steam`
  - Required: `steam_appid`
  - Launch: open `steam://rungameid/<appid>`
- `exec`
  - Required: `exec`
  - Optional: `args`, `working_dir`, `env` (simple key/value overrides)
  - Launch: `subprocess.Popen([...])`
- `desktop`
  - Required: `desktop_id` (or `desktop_file` path)
  - Launch: via `Gio.DesktopAppInfo` (fallbacks: `gtk-launch` / `xdg-open`)

## Visual customization approach per game
Each game entry includes a `visual` section with:
- `style`: selects a built-in template (`phone_icon`, `gb_cartridge`, later `switch_cartridge`, etc.)
- `accent` and other simple theme parameters
- `subtitle` (optional) for small extra context (“Steam”, “Non‑Steam”, “Modded”, etc.)
- `asset_dir`: a per-game folder for images

Optional curation fields (top-level per `[[game]]`):
- `favorite = true|false` to pin/favor (also used for “Favorites” filtering)
- `tags = ["..."]` for future grouping/filtering (v1 shows tags in the details pane)

Local state (non-destructive):
- Curate-mode overrides (favorites/style/subtitle/tags) can be changed from the UI without editing TOML; overrides are stored in:
  - `~/.local/state/linux-game-cosmetics-hub/state.json` (respects `XDG_STATE_HOME`)

Per-style templates:
- Implemented as separate rendering components that consume the same “game model”.
- Templates own their widget layout + CSS classes and expect certain optional assets.
- Templates should degrade gracefully if an asset is missing (use fallback colors/text).

Example assets convention (per game):
- `cover.png` / `cover.jpg` (optional)
- `icon.png` / `icon.jpg` (optional)
- `cartridge_label.png` / `cartridge_label.jpg` (optional; used by cartridge styles)
- (Steam sync also drops `header.jpg`, `logo.png`, `library_hero.jpg` for optional future use)

## Future upgrades (stretch goals)
- Optional library import helpers:
  - Parse Steam shortcuts / non‑Steam shortcuts
  - Scan for `.desktop` launchers
- Drag-and-drop rearranging + editing UI
- More templates:
  - `switch_cartridge`, `snes_box`, “folder widget”, “phone folder”, etc.
- Search, tags, collections, “shelves”
- Controller navigation mode
- Per-game launch profiles (Proton toggles, env presets, wrapper scripts)
- Animations/transitions (kept tasteful + optional)
- Cache/pre-render thumbnails for faster startup

## Open questions / decisions to make later
- GTK3 vs GTK4 (current v1 code uses GTK3; we can revisit later)
- Config schema details:
  - Allow `command` string vs `exec + args` (security + quoting tradeoffs)
  - Support multiple launch targets per game (e.g., “Modded”, “Vanilla”)
- How much of Steam integration is worth doing (beyond launching by appid)
- Whether to support custom per-game CSS snippets (powerful, but easy to overcomplicate)

## Development log (today)
### 2026-03-23
- Created project directory `git/ar-homelab/projects/linux-game-cosmetics-hub/`.
- Initialized a standalone git repo (branch: `main`).
- Implemented a v1 vertical slice (code-level; depends on GTK bindings being installed on the machine):
  - TOML config loader (`config/games.example.toml` → app model)
  - GTK3 UI shell with a grid of games
  - Two visual templates: `phone_icon` and `gb_cartridge`
  - Launch handling for `steam` (URI) and `exec` (subprocess)
- Added sample tracked asset folders (empty) under `assets/games/` and `assets/styles/`.
- Added user-local desktop integration scripts:
  - `scripts/install_local.sh` installs a menu entry + icon and creates `~/.config/linux-game-cosmetics-hub/games.toml` if missing
  - `scripts/uninstall_local.sh` removes the menu entry + icon (preserves config)
- Added import helpers to auto-generate game entries from the local machine (Steam + `.desktop`):
  - `scripts/import_steam.py`, `scripts/import_desktop.py`, `scripts/apply_steam_import.py`, `scripts/scaffold_assets.py`
- Expanded v1 UX + visuals:
  - Added a search bar, sorting, and multiple templates (`phone_icon`, `gb_cartridge`, `switch_cartridge`)
  - Added per-game visual fields: `accent` and optional `subtitle`
  - Added a selection-based UI with a details pane (single-click select; double-click/Enter launch)
- Added curation + organization features:
  - Shelves: All / Favorites / Steam / Non‑Steam + dynamic tag shelves from `tags = [...]`
  - Right-click context menu on tiles (favorite, launch, open assets/config, copy id)
  - Local persisted overrides in `~/.local/state/linux-game-cosmetics-hub/state.json` (favorites/style/subtitle/tags)
  - Curate mode UI with export to `games.curated.toml`
- Added real-world “get to pretty fast” tooling:
  - Steam art sync from local Steam cache to per-game assets: `scripts/sync_steam_assets.py`
  - Safe config activation helper (controls what the menu/desktop launcher opens): `scripts/activate_config.sh`
  - Desktop shortcut creator for Cinnamon desktop icon: `scripts/create_desktop_shortcut.sh`
- Improved non‑Steam handling:
  - Added `launch_kind = "desktop"` and games-only `.desktop` importing (`--games-only`)
  - Added a desktop-games config generator: `scripts/apply_desktop_games_import.py`
  - Added `env = { ... }` support for `launch_kind = "exec"`
- Added usability polish:
  - Status line feedback for launch/export/favorite actions
  - Keyboard shortcuts: Ctrl+F search, Enter launch, F favorite, Ctrl+O assets, Ctrl+K config, Ctrl+Shift+S export
