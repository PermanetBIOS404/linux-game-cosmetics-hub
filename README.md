# Linux Game Cosmetics Hub

Linux Game Cosmetics Hub is a visual home for the gaming-related software on your Linux computer.
It lets you organize items with covers, categories, tags, favorites, and different visual styles,
then launch them from one library.

You can use the Hub for:

- Steam games
- Non-Steam games
- Emulators
- Game launchers
- Gaming applications
- Java/JAR programs and game servers
- Demos
- Utilities and tools
- Other gaming-related software

The Hub does not replace Steam, an emulator, a launcher, or any other application. It does not
install those programs for you. It gives software that is already available on your computer one
organized, visual home.

## What's New: GUI Library Manager

Library changes previously required working directly with the Hub's configuration file in many
cases. The new GUI Library Manager makes normal library management available inside the Hub.

You can now use the graphical interface to:

- Add items
- Edit existing items
- Remove items from the Hub
- Choose and replace covers
- Choose how an item launches
- Set display names and subtitles
- Set categories and tags
- Mark items as favorites
- Select visual styles and accent colors
- Select program files and working directories
- Add optional launch arguments
- Add environment variables when an executable needs them
- Search installed Linux desktop applications
- Add Java programs and server JARs
- See changes without restarting the Hub

Advanced users can still edit the TOML configuration file directly, but TOML knowledge is no
longer required for normal library management.

## Quick Start: Using the New Library Manager

1. Open Linux Game Cosmetics Hub.
2. Click **Manage Library…** near the top of the window.
3. The Library Manager shows the items already in your Hub.
4. Select an existing item, or use one of these actions:
   - **Add Item…** adds something new.
   - **Edit Item…** changes the selected item.
   - **Remove Item…** removes the selected item from the Hub.
5. Close the Library Manager when you are finished to return to the normal Hub.

You do not need to open a terminal or understand the Hub's configuration format to use these
actions.

## Adding Something to the Hub

1. Open **Manage Library…**.
2. Click **Add Item…**.
3. Enter the name you want displayed in the Hub.
4. The Hub automatically creates a safe, unique ID for the item.
5. Choose the launch type that matches what you are adding.
6. Fill in the fields shown for that launch type.
7. Optionally add a category, subtitle, tags, favorite status, visual style, and accent color.
8. Optionally choose a cover or request Steam artwork for a Steam item.
9. Click **Save Item**.
10. The new item should appear in the Hub immediately. You do not need to restart it.

The ID is the Hub's internal name for an item. Most users should leave the automatically generated
ID alone. Change it only if you have a specific reason and know that nothing else relies on the old
ID.

Categories are flexible. The editor suggests choices such as Games, Gaming Apps, Emulator,
Launcher, Server, Demo, Tools, and Included Content, but you can type a different category.

## Which Launch Type Should I Choose?

Choose the option that best matches how you normally open the software.

### Steam

Use **Steam** when the item is a Steam game or another Steam launch target.

- Enter the item's numeric Steam AppID.
- For example, if its AppID were `123456`, enter `123456`.
- The Hub asks Steam to launch that AppID.
- The Hub does not copy, reinstall, or move the Steam game.

### Desktop Application

Use **Desktop Application** for Linux applications that already appear in your normal KDE,
Cinnamon, or other desktop application menu.

Examples include:

- Prism Launcher
- Discord
- An installed emulator
- A Flatpak application
- Another native Linux application

Click **Browse Installed Apps…** to search applications detected from standard Linux application
menu locations. If the application already appears in your desktop's application menu, try this
option before manually looking for its program file.

You can also choose a specific `.desktop` file. A desktop file is the small launcher definition
Linux desktops use for application-menu entries.

### Executable

Use **Executable** for a program launched directly from a file.

Examples include:

- A downloaded native Linux game
- An AppImage
- A custom-built program
- A portable game launcher

The fields mean:

- **Executable:** the program file you want the Hub to launch.
- **Arguments:** optional extra instructions given to the program when it starts.
- **Working directory:** the folder the program expects to start from.
- **Environment:** advanced optional settings, entered one per line as `NAME=VALUE`.

Most simple executable entries need only a display name and the executable file. Leave optional
fields empty unless the program's instructions say they are needed.

### Java / JAR

Use **Java / JAR** for software distributed as a `.jar` file.

Examples include:

- A Minecraft-related launcher
- A Java game
- A game server JAR

To add one:

1. Choose the Java executable, or keep the Java command the Hub found automatically.
2. Choose the `.jar` file.
3. Add optional arguments if the program or server needs them.
4. Choose a working directory if it stores configuration, worlds, or other files there.

The Hub does not install Java. Java must already be installed and available on the computer.

## Adding a Cover

The Add/Edit window includes the Hub's existing cover system.

- Click **Choose Custom Cover…** to select an image from your computer.
- The selected image is previewed before you save.
- The Hub stores an imported custom cover as Hub artwork for that item.
- Existing artwork remains in place unless you choose a replacement.
- Steam items can request artwork through the existing Steam artwork fetching system.

Online artwork fetching is currently Steam-focused. There is not yet a general-purpose Internet
image search for every non-Steam application. For arbitrary non-Steam software, choose a local
image or use the local/generated artwork already available to the Hub.

## Editing an Existing Item

You can open editing in any of these ways:

- Open **Manage Library…**, select an item, and click **Edit Item…**.
- Select an item in the main Hub and click **Edit / Remove…** in the detail pane.
- Right-click an item's tile and choose **Edit / Remove Item…**.

You can change the name, launch information, category, subtitle, tags, favorite status, description,
visual style, accent, asset folder, and cover. Only the fields that apply to the selected launch
type need to be filled in.

Click **Save Item** when finished. The Hub validates the change, saves it, and refreshes the library
automatically.

## Removing an Item

> **IMPORTANT:** Removing an item from Linux Game Cosmetics Hub normally removes only the Hub
> entry. It does not uninstall or delete the software represented by that entry.

Removing an entry does not automatically delete:

- The actual game
- The installed application
- ROMs
- ISOs
- Saves
- Minecraft worlds
- Server worlds
- JAR files
- Executable files or AppImages
- Steam installations
- Working directories

Hub covers and other Hub artwork are also preserved by default.

The removal dialog has an optional **Also remove this item's Hub cover/assets** checkbox. It is
available only when the asset folder is inside the Hub-owned games artwork area and is not shared
with another item. External folders and shared asset folders are not eligible for automatic
removal.

## Example Workflows

### Add Discord or another installed Linux application

1. Open **Manage Library…** and click **Add Item…**.
2. Choose **Desktop Application**.
3. Click **Browse Installed Apps…** and search for the application.
4. Select it, then add any category, tags, favorite status, or cover you want.
5. Click **Save Item**.

### Add an AppImage

1. Open **Manage Library…** and click **Add Item…**.
2. Choose **Executable**.
3. Click **Choose File…** and select the AppImage.
4. Optionally choose its working directory and add a cover.
5. Click **Save Item**.

The AppImage must already have permission to run. The Hub does not change file permissions.

### Add a Steam game

1. Open **Manage Library…** and click **Add Item…**.
2. Choose **Steam**.
3. Enter the numeric Steam AppID.
4. Optionally add a category, tags, favorite status, and cover.
5. Click **Save Item**.

### Add a server JAR

1. Open **Manage Library…** and click **Add Item…**.
2. Choose **Java / JAR**.
3. Choose Java and the server's `.jar` file.
4. Choose the server directory as its working directory.
5. Add any arguments required by the server.
6. Click **Save Item**.

The Hub launches the server but does not manage or delete its world or server directory.

## Organizing Your Library

Each item can be organized and personalized with:

- **Categories:** broad groups such as Games, Emulators, Launchers, Servers, or Tools. Categories
  appear as filters in the Hub.
- **Shelves:** convenient views such as All Items, Favorites, Steam, Non-Steam, Steam tools, and tag
  shelves.
- **Favorites:** mark frequently used items so they appear in the Favorites shelf and sort first
  when favorite sorting is selected.
- **Tags:** flexible labels for themes, platforms, multiplayer, controller support, or anything else
  useful to you.
- **Search:** find items by display name or ID.
- **Sorting:** organize the visible library by favorites, name, or visual style.
- **Subtitle:** a short secondary label shown with an item.
- **Description:** extra information shown in the detail pane.
- **Visual style:** choose `phone_icon`, `gb_cartridge`, or `switch_cartridge` to change how the item
  is presented.
- **Accent:** add a custom color to the item's appearance.

The **Curate** controls remain available for quick visual and organizational overrides. Advanced
users can export those choices as a curated configuration snapshot.

## Normal Controls

- Single-click an item to select it and show its details.
- Double-click an item to launch it.
- Press `Enter` to launch the selected item.
- Right-click an item to open its context actions.

Keyboard shortcuts:

- `Ctrl+F`: focus the search box
- `Enter`: launch the selected item
- `F`: toggle favorite for the selected item
- `Ctrl+O`: open the selected item's asset folder
- `Ctrl+K`: open the active configuration file
- `Ctrl+R`: reload the configuration, state, and images
- `Ctrl+Shift+S`: export a curated configuration snapshot

## Where Your Library Is Stored

Normal users do not need to edit these files manually.

The default active library configuration is:

```text
~/.config/linux-game-cosmetics-hub/games.toml
```

Favorites and other lightweight curation overrides are stored by default in:

```text
~/.local/state/linux-game-cosmetics-hub/state.json
```

The Hub follows the XDG Base Directory standard used by Linux applications. If your system defines
`XDG_CONFIG_HOME` or `XDG_STATE_HOME`, the Hub uses those locations instead of the defaults above.
The Library Manager always writes to the configuration file loaded by the running Hub.

## Safety and Backups

When you save an Add, Edit, or Remove action, the Hub:

1. Checks that required fields are present.
2. Rejects duplicate IDs.
3. Builds a temporary copy of the updated configuration.
4. Loads and verifies that temporary copy.
5. Creates a timestamped backup of the previous configuration.
6. Safely replaces the active configuration.
7. Reloads the library so the result appears immediately.

Backups are placed beside the active configuration with names similar to:

```text
games.toml.backup-20260830_123456_123456
```

More technically, the Hub writes and `fsync`s a temporary file in the same directory, validates it,
copies the previous file, then uses `os.replace` for an atomic replacement. This reduces the chance
of leaving a partially written configuration after a crash or interruption.

The serializer retains item order and every field in the Hub's current supported configuration
schema. See [Current Limitations](#current-limitations) for the behavior of unknown future extension
keys.

## Installation / Running From Repository

This section is for installing, setting up, or developing the Hub. It is not required for everyday
Library Manager use after the Hub is installed.

### Requirements

- Python 3.11 or newer
- GTK 3
- PyGObject and GI typelibs for Gtk, Gdk, GdkPixbuf, Gio, GLib, and Pango
- `xdg-open` for standard desktop-integration fallbacks

Use the corresponding system packages from your Linux distribution.

### Run from the repository

From the project directory:

```bash
./scripts/run_dev.sh
```

### Install a user-local launcher

```bash
./scripts/install_local.sh
```

This creates a launcher and application-menu entry in standard user-local XDG locations. It does
not install system packages.

To create an optional desktop shortcut:

```bash
./scripts/create_desktop_shortcut.sh
```

The application is intended to work on Linux Mint Cinnamon and Fedora KDE. It uses GTK3 and standard
Linux desktop mechanisms rather than Cinnamon-only, KDE-only, GNOME Shell-only, Ubuntu-only, or
Fedora-only APIs.

## Technical Details: Launching and Artwork

The configuration schema has three underlying launch kinds:

- `steam` opens `steam://rungameid/<appid>` through Gio or `xdg-open`.
- `exec` starts a program with an optional argument list, working directory, and environment
  overrides. The Java/JAR convenience mode is stored as this kind with `-jar` arguments.
- `desktop` resolves an installed desktop ID through Gio or launches a selected `.desktop` file.

Desktop discovery follows `XDG_DATA_HOME` and `XDG_DATA_DIRS`. This supports user and system
application-menu entries, including session-provided Flatpak exports, without hard-coding a
distribution-specific location.

Each item normally has an artwork directory under:

```text
<config base>/assets/games/<item_id>/
```

Recognized artwork names include:

- `cover_custom.png`, `cover_custom.jpg`, or `cover_custom.jpeg`
- `cover.png`, `cover.jpg`, or `cover.jpeg`
- `icon.png` or `icon.jpg`
- `cartridge_label.png` or `cartridge_label.jpg`
- `header.jpg`, `logo.png`, and `library_hero.jpg`

Imported custom covers are normalized to `cover_custom.png`, which gives them priority over synced
or generated artwork. The Library Manager and **Generate Covers (Online)** action use the same
artwork conventions and Steam artwork fetching path.

## Advanced Import and Asset Tools

These scripts are optional tools for bulk imports and advanced asset work. The GUI Library Manager
is the recommended way to add individual items.

- `scripts/import_steam.py`: discover installed Steam manifests
- `scripts/import_desktop.py`: discover desktop entries
- `scripts/apply_steam_import.py`: generate a curated Steam configuration
- `scripts/apply_desktop_games_import.py`: generate a games-only desktop configuration
- `scripts/scaffold_assets.py`: create item asset directories
- `scripts/sync_steam_assets.py`: copy compatible artwork from the local Steam cache
- `scripts/activate_config.sh`: activate another TOML configuration

## Repository Layout

- `src/cosmetic_hub/`: application, configuration, launching, cover, and GTK UI code
- `config/games.example.toml`: tracked example configuration
- `assets/styles/`: tracked shared style assets and application icon
- `assets/games/`: tracked sample asset directories
- `scripts/`: installation, import, activation, and asset helpers
- `packaging/`: desktop-entry template
- `tests/`: focused standard-library unit tests

The real active configuration and its item artwork are machine-local rather than Git-tracked.

## Tests

The project uses Python's standard-library test runner:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -B -m unittest discover -s tests -v
```

The tests use temporary configuration files and directories. They do not alter the active user's
library, launch games, modify Steam, or delete external assets.

## Current Limitations

- General online artwork search for arbitrary non-Steam software is not currently implemented.
  Existing online fetching is primarily for Steam artwork.
- There is no bulk editing yet.
- There is no bulk removal yet.
- Items cannot currently be reordered with drag and drop.
- Java/JAR mode does not install Java.
- Moving or copying a configuration between computers may require changing machine-specific
  executable paths, working directories, desktop files, or Java/JAR paths.
- Unknown future custom TOML extension keys may not survive GUI serialization. Timestamped backups
  preserve the complete previous file so it can be recovered or compared.
