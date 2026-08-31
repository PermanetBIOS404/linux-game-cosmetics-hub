# Linux Game Cosmetics Hub

Linux Game Cosmetics Hub is a customizable, multipurpose Linux gaming hub. It provides a
personal visual library for organizing and launching gaming-related software without trying to
replace Steam, an emulator manager, or the applications themselves.

The Hub can organize and launch:

- Steam and non-Steam games
- Emulators and emulator frontends
- Game launchers and gaming applications
- Java game launchers and server JARs
- Demos, included content, utilities, and tools
- Other software that belongs in a personal gaming setup

Every item can have its own cover, visual style, accent, subtitle, category, favorite status, and
tags. The library supports Steam AppIDs, executable commands, and standard Linux desktop entries.

## Main features

- GTK3-native library grid and details pane
- Built-in GUI Library Manager for adding, editing, and removing items
- Steam, executable, desktop-entry, and Java/JAR creation workflows
- Searchable discovery of installed desktop applications through XDG data locations
- File and folder choosers for executables, JARs, desktop files, working directories, and assets
- Custom cover upload with preview
- Existing online Steam cover fetching and local cover generation
- Per-item asset directories and compatible Steam artwork
- `phone_icon`, `gb_cartridge`, and `switch_cartridge` visual styles
- Categories, shelves, favorites, tags, descriptions, search, and sorting
- Atomic active-config writes with validation and timestamped backups
- Live library refresh after Add, Edit, and Remove

## Requirements

- Python 3.11 or newer
- GTK 3
- PyGObject and GI typelibs for Gtk, Gdk, GdkPixbuf, Gio, GLib, and Pango
- `xdg-open` for standard desktop integration fallbacks

Use the corresponding system packages from your distribution. The application is intended to work
on Linux Mint Cinnamon and Fedora KDE without relying on either desktop's private APIs.

## Running and desktop integration

The normal active config is:

```text
~/.config/linux-game-cosmetics-hub/games.toml
```

It respects `XDG_CONFIG_HOME`. Local curation state respects `XDG_STATE_HOME` and defaults to:

```text
~/.local/state/linux-game-cosmetics-hub/state.json
```

For a repository run:

```bash
./scripts/run_dev.sh
```

For user-local application-menu integration:

```bash
./scripts/install_local.sh
```

The installer creates a launcher and desktop entry under standard user-local XDG locations. It does
not install system packages. `scripts/create_desktop_shortcut.sh` can create an optional desktop
shortcut.

## Adding, Editing, and Removing Items

Normal library management does not require a terminal or manual TOML editing.

### Add an item

1. Open Linux Game Cosmetics Hub.
2. Select **Manage Library…**.
3. Select **Add Item…**.
4. Enter a display name. The Hub generates a safe, unique ID; advanced users may edit it.
5. Choose a launch type:
   - **Steam:** enter the numeric Steam AppID.
   - **Executable:** choose an executable, enter optional shell-style arguments, choose a working
     directory, and optionally enter `NAME=VALUE` environment overrides.
   - **Desktop application:** search detected installed applications or choose a `.desktop` file.
   - **Java / JAR:** choose Java and the JAR, then add optional JAR arguments and a working directory.
6. Choose any category, subtitle, tags, favorite status, style, accent, and asset folder. Suggested
   categories include Games, Gaming Apps, Emulator, Launcher, Server, Demo, Tools, and Included
   Content, but categories remain free-form.
7. In the Cover section, optionally choose a local image and preview it. Steam items can request the
   existing online cover generator after saving.
8. Select **Save Item**. The active config is updated and the new tile appears immediately.

Java/JAR mode remains backward-compatible: it is saved as an ordinary `launch_kind = "exec"` entry
with `-jar` arguments.

### Edit an item

Open **Manage Library…**, select an item, and choose **Edit Item…**. You can also use
**Edit / Remove…** in the details pane or a tile's right-click menu.

The editor exposes the same applicable fields used during creation. Existing covers remain in place
unless replaced. Saving validates the edited item, rejects duplicate IDs, writes the active config,
and refreshes the tile, shelves, categories, and details pane without restarting the Hub.

### Remove an item

Open the Library Manager, select an item, and choose **Remove Item…**. The confirmation explains that
only the Hub entry is removed:

- The external game or application is not uninstalled.
- Executables, JARs, server worlds, ROMs, saves, and working directories are not deleted.
- Hub cover/assets are preserved by default.

An optional **Also remove this item's Hub cover/assets** checkbox is available only when the folder is
inside the Hub-owned games asset tree and is not shared by another entry. External or shared folders
are never eligible for automatic removal.

## Config-writing safety

The Library Manager always targets the config that the running Hub loaded. Before replacement it:

1. Validates required fields and duplicate IDs.
2. Serializes the existing library plus the requested mutation.
3. Writes and `fsync`s a temporary file beside the active config.
4. Loads and validates the staged TOML.
5. Creates a timestamped `games.toml.backup-*` copy of the prior config.
6. Atomically replaces the active config.

The serializer uses the existing `[[game]]` schema and retains entry order and all supported fields.

## Launch model

The stable config schema has three launch kinds:

- `steam`: opens `steam://rungameid/<appid>` through Gio or `xdg-open`.
- `exec`: launches an executable with optional argument list, working directory, and environment
  overrides. Java/JAR items use this kind.
- `desktop`: resolves an installed desktop ID through Gio or launches a selected `.desktop` file.

Desktop discovery uses `XDG_DATA_HOME` and `XDG_DATA_DIRS`, so user, system, Flatpak-exported, and
other session-provided application directories work without distro-specific paths.

## Covers and visual assets

Each item normally owns a directory under:

```text
<config base>/assets/games/<item_id>/
```

Supported conventional names include:

- `cover_custom.png`, `cover_custom.jpg`, or `cover_custom.jpeg`
- `cover.png`, `cover.jpg`, or `cover.jpeg`
- `icon.png` or `icon.jpg`
- `cartridge_label.png` or `cartridge_label.jpg`
- `header.jpg`, `logo.png`, and `library_hero.jpg`

Custom uploads are normalized to `cover_custom.png` so they retain priority over generated or synced
art. The Library Manager uses this same convention and the same online Steam-art path as the existing
**Generate Covers (Online)** action.

## Organization and controls

- Single-click selects an item and shows its details.
- Double-click or Enter launches it.
- Shelves include All Items, Favorites, Steam, Non-Steam, Steam tools, and configured tag shelves.
- Arbitrary categories appear as category filters.
- `Curate` provides lightweight state overrides and curated-config export.

Keyboard shortcuts:

- `Ctrl+F`: focus search
- `Enter`: launch selected item
- `F`: toggle favorite
- `Ctrl+O`: open selected asset folder
- `Ctrl+K`: open active config
- `Ctrl+R`: reload config, state, and images
- `Ctrl+Shift+S`: export a curated config snapshot

## Optional import and asset helpers

These scripts remain useful for bulk or advanced workflows; the GUI is the normal workflow for
individual items.

- `scripts/import_steam.py`: discover installed Steam manifests
- `scripts/import_desktop.py`: discover desktop entries
- `scripts/apply_steam_import.py`: generate a curated Steam config
- `scripts/apply_desktop_games_import.py`: generate a games-only desktop config
- `scripts/scaffold_assets.py`: create asset directories
- `scripts/sync_steam_assets.py`: copy compatible art from the local Steam cache
- `scripts/activate_config.sh`: activate another TOML config

## Repository layout

- `src/cosmetic_hub/`: application, config, launch, cover, and GTK UI code
- `config/games.example.toml`: tracked example schema
- `assets/styles/`: tracked shared style assets and application icon
- `assets/games/`: tracked sample directories only
- `scripts/`: installation, import, activation, and asset helpers
- `packaging/`: desktop-entry template
- `tests/`: focused standard-library unit tests

The real active config and its item artwork are deliberately machine-local rather than Git-tracked.

## Portability notes

- Paths are represented with `pathlib`; the application does not contain user-specific home paths.
- Config, state, cache, data, and desktop discovery honor XDG environment variables.
- Desktop launching uses Gio with `gtk-launch`/`xdg-open` fallbacks.
- No Cinnamon-only, KDE-only, GNOME Shell-only, Ubuntu-only, or Fedora-only API is required.
- External executable paths stored in an individual user's config may still need adjustment when a
  config is copied to another account or machine.

## Tests

The project uses Python's standard-library test runner:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -B -m unittest discover -s tests -v
```

The tests use temporary configs and directories. They do not touch the active user config, launch
games, modify Steam, or delete external assets.
