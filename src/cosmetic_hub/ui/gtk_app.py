from __future__ import annotations

import logging
import os
import shutil
import threading
from dataclasses import replace
from pathlib import Path
import subprocess

import gi  # type: ignore

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Gio", "2.0")
gi.require_version("GdkPixbuf", "2.0")

from gi.repository import Gdk, GdkPixbuf, Gio, Gtk  # type: ignore  # noqa: E402
from gi.repository import GLib  # type: ignore  # noqa: E402

from cosmetic_hub.config import load_hub_config
from cosmetic_hub.config_store import (
    add_entry,
    can_remove_asset_dir,
    edit_entry,
    remove_entry,
    write_hub_config_atomic,
)
from cosmetic_hub.covers import (
    download_steam_cover,
    first_cover_source,
    has_cover,
    has_real_cover,
    steam_appid_for_entry,
)
from cosmetic_hub.exporter import write_curated_config
from cosmetic_hub.launcher import launch_game
from cosmetic_hub.model import GameEntry, HubConfig
from cosmetic_hub.state import HubState, load_state, save_state
from cosmetic_hub.ui.library_manager import EditorResult, show_library_manager
from cosmetic_hub.ui.templates import build_game_widget


def _load_css(css_text: str) -> None:
    provider = Gtk.CssProvider()
    provider.load_from_data(css_text.encode("utf-8"))
    screen = Gdk.Screen.get_default()
    if screen is None:
        return
    Gtk.StyleContext.add_provider_for_screen(screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


_CSS = """
.hub-window {
  background-color: #05070A;
  background-image:
    radial-gradient(circle at top left, rgba(60, 255, 145, 0.16), transparent 30%),
    radial-gradient(circle at 92% 8%, rgba(42, 118, 255, 0.10), transparent 26%),
    linear-gradient(180deg, #080B0F 0%, #05070A 100%);
}

.game-tile {
  background-color: #12161B;
  background-image:
    linear-gradient(180deg, rgba(255,255,255,0.04), rgba(0,0,0,0.10)),
    radial-gradient(circle at top, rgba(255,255,255,0.05), transparent 45%);
  border: 1px solid rgba(255,255,255,0.08);
  border-radius: 16px;
  padding: 10px;
  box-shadow:
    inset 0 1px 0 rgba(255,255,255,0.05),
    inset 0 -1px 0 rgba(0,0,0,0.25),
    0 0 0 1px rgba(0,0,0,0.12);
  transition: 150ms ease;
}
.game-tile:hover {
  border-color: rgba(96, 255, 139, 0.30);
  box-shadow:
    inset 0 1px 0 rgba(255,255,255,0.05),
    inset 0 -1px 0 rgba(0,0,0,0.25),
    0 0 0 1px rgba(96,255,139,0.14),
    0 0 16px rgba(96,255,139,0.08);
}
.tile-selected .game-tile {
  border-color: rgba(96, 255, 139, 0.55);
  background-color: #161C20;
  background-image:
    linear-gradient(180deg, rgba(96,255,139,0.12), rgba(0,0,0,0.06)),
    radial-gradient(circle at top, rgba(255,255,255,0.05), transparent 45%);
  box-shadow:
    0 0 0 1px rgba(96,255,139,0.20),
    0 0 24px rgba(96,255,139,0.12),
    inset 0 1px 0 rgba(255,255,255,0.05);
}
.tile-selected .phone-icon-frame { background: rgba(96,255,139,0.08); }
.game-accent-bar {
  border-radius: 999px;
  box-shadow:
    0 0 0 1px rgba(255,255,255,0.06),
    0 0 16px rgba(96,255,139,0.18);
}
.tile-selected .game-accent-bar {
  box-shadow:
    0 0 0 1px rgba(96,255,139,0.35),
    0 0 18px rgba(96,255,139,0.38);
}
.tile-badge {
  color: rgba(237,239,247,0.40);
  background-color: rgba(255,255,255,0.04);
  background-image: linear-gradient(180deg, rgba(255,255,255,0.05), rgba(0,0,0,0.04));
  border: 1px solid rgba(255,255,255,0.08);
  border-radius: 999px;
  padding: 2px 8px;
  margin-bottom: 2px;
  min-height: 18px;
  font-size: 10px;
  font-weight: 700;
}
.tile-selected .tile-badge {
  color: rgba(240,255,244,0.95);
  background-color: rgba(96,255,139,0.12);
  background-image: linear-gradient(180deg, rgba(96,255,139,0.22), rgba(0,0,0,0.02));
  border-color: rgba(96,255,139,0.28);
  box-shadow: 0 0 12px rgba(96,255,139,0.10);
}

.search-entry {
  background-color: rgba(255,255,255,0.05);
  background-image: linear-gradient(180deg, rgba(255,255,255,0.04), transparent);
  color: #EDEFF7;
  border: 1px solid rgba(96,255,139,0.15);
  border-radius: 12px;
  padding: 10px;
}
.pill {
  background-color: rgba(255,255,255,0.05);
  background-image: linear-gradient(180deg, rgba(96,255,139,0.08), rgba(0,0,0,0.05));
  color: rgba(237,239,247,0.90);
  border: 1px solid rgba(96,255,139,0.16);
  border-radius: 999px;
  padding: 8px 10px;
}
.pill:hover { border-color: rgba(96,255,139,0.28); }
.sidebar {
  background-color: rgba(255,255,255,0.02);
  background-image:
    linear-gradient(180deg, rgba(96,255,139,0.04), transparent),
    radial-gradient(circle at 0% 0%, rgba(255,255,255,0.06), transparent 32%);
  border: 1px solid rgba(96,255,139,0.10);
  border-radius: 16px;
  padding: 8px;
}
.sidebar-row {
  border-radius: 12px;
  padding: 8px 10px;
  background-color: rgba(255,255,255,0.02);
  background-image: linear-gradient(180deg, rgba(255,255,255,0.02), rgba(0,0,0,0.04));
}
.sidebar-row:hover { background-color: rgba(96,255,139,0.06); }
.sidebar-row:selected {
  background-color: rgba(96,255,139,0.10);
  border: 1px solid rgba(96,255,139,0.22);
}

.category-panel {
  background-color: rgba(255,255,255,0.03);
  background-image:
    linear-gradient(180deg, rgba(96,255,139,0.06), transparent),
    radial-gradient(circle at top right, rgba(255,255,255,0.08), transparent 40%);
  border: 1px solid rgba(96,255,139,0.12);
  border-left: 4px solid rgba(96,255,139,0.72);
  border-radius: 16px;
  padding: 12px;
  box-shadow:
    inset 0 1px 0 rgba(255,255,255,0.04),
    0 0 18px rgba(96,255,139,0.04);
}
.category-panel-title {
  color: #EDEFF7;
  font-weight: 800;
}
.category-panel-subtitle {
  color: rgba(237,239,247,0.68);
  margin-bottom: 2px;
}
.category-chip {
  background-color: rgba(255,255,255,0.05);
  background-image:
    linear-gradient(180deg, rgba(96,255,139,0.07), rgba(0,0,0,0.05)),
    radial-gradient(circle at top, rgba(255,255,255,0.04), transparent 40%);
  border: 1px solid rgba(96,255,139,0.14);
  border-radius: 14px;
  padding: 0;
  min-height: 72px;
}
.category-chip:hover { border-color: rgba(96,255,139,0.28); }
.category-chip-active {
  background-color: rgba(96,255,139,0.14);
  background-image:
    linear-gradient(180deg, rgba(96,255,139,0.18), rgba(0,0,0,0.05)),
    radial-gradient(circle at top, rgba(255,255,255,0.05), transparent 40%);
  border-color: rgba(96,255,139,0.40);
  box-shadow:
    0 0 0 1px rgba(96,255,139,0.12),
    0 0 16px rgba(96,255,139,0.08);
}
.category-chip-shell {
  border-radius: 14px;
  background: transparent;
}
.category-chip-stripe {
  background: linear-gradient(180deg, rgba(96,255,139,0.95), rgba(64,119,255,0.70));
  min-width: 6px;
  border-radius: 14px 0 0 14px;
}
.category-chip-body {
  padding: 10px 12px;
}
.category-chip-name {
  color: #EDEFF7;
  font-weight: 700;
}
.category-chip-count {
  color: rgba(237,239,247,0.66);
  font-size: 11px;
}

.phone-icon-frame {
  background: rgba(255,255,255,0.04);
  border-radius: 18px;
  padding: 10px;
}

.switch-strip {
  background: #D7263D;
  border-radius: 10px;
  padding: 6px 10px;
}
.switch-strip-label { color: rgba(255,255,255,0.92); font-weight: 700; }

.cartridge-frame {
  background: #2A2C35;
  border: 1px solid rgba(255,255,255,0.08);
  border-radius: 10px;
  padding: 10px;
}
.cartridge-notch {
  background: rgba(0,0,0,0.20);
  border-radius: 6px;
  min-height: 10px;
}

.title {
  color: #EDEFF7;
  font-weight: 700;
}
.subtitle {
  color: rgba(237,239,247,0.75);
}

.details {
  background-color: rgba(255,255,255,0.03);
  background-image:
    linear-gradient(180deg, rgba(96,255,139,0.05), transparent),
    radial-gradient(circle at 100% 0%, rgba(255,255,255,0.08), transparent 35%);
  border: 1px solid rgba(96,255,139,0.12);
  border-radius: 16px;
  padding: 14px;
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.03);
}
.details-hero {
  background-color: rgba(255,255,255,0.04);
  background-image:
    linear-gradient(180deg, rgba(96,255,139,0.05), rgba(0,0,0,0.04)),
    radial-gradient(circle at 50% 0%, rgba(255,255,255,0.04), transparent 40%);
  border-radius: 14px;
  border: 1px solid rgba(96,255,139,0.10);
  box-shadow:
    inset 0 1px 0 rgba(255,255,255,0.03),
    0 0 16px rgba(96,255,139,0.05);
}
.details-hero-selected {
  background-image:
    linear-gradient(180deg, rgba(96,255,139,0.10), rgba(0,0,0,0.04)),
    radial-gradient(circle at 50% 0%, rgba(255,255,255,0.06), transparent 40%);
  border-color: rgba(96,255,139,0.18);
  box-shadow:
    inset 0 1px 0 rgba(255,255,255,0.04),
    0 0 22px rgba(96,255,139,0.09);
}
.details-title { color: #EDEFF7; font-weight: 800; font-size: 18px; }
.details-meta { color: rgba(237,239,247,0.70); }
.details-focus {
  color: rgba(240,255,244,0.95);
  background-color: rgba(96,255,139,0.10);
  background-image: linear-gradient(180deg, rgba(96,255,139,0.20), rgba(0,0,0,0.04));
  border: 1px solid rgba(96,255,139,0.22);
  border-radius: 999px;
  padding: 4px 10px;
  font-weight: 700;
  letter-spacing: 0.6px;
}
.status { color: rgba(237,239,247,0.70); }
"""

_APP_ICON_NAME = "linux-game-cosmetics-hub"


def _show_error(parent: Gtk.Window, title: str, message: str) -> None:
    dialog = Gtk.MessageDialog(
        transient_for=parent,
        modal=True,
        message_type=Gtk.MessageType.ERROR,
        buttons=Gtk.ButtonsType.OK,
        text=title,
    )
    dialog.format_secondary_text(message)
    dialog.run()
    dialog.destroy()


def _build_header(title: str, config_path: Path) -> Gtk.Widget:
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    label_title = Gtk.Label(label=title)
    label_title.get_style_context().add_class("title")
    label_title.set_xalign(0.0)

    label_sub = Gtk.Label(label=str(config_path))
    label_sub.get_style_context().add_class("subtitle")
    label_sub.set_xalign(0.0)

    box.pack_start(label_title, False, False, 0)
    box.pack_start(label_sub, False, False, 0)
    return box


def _first_existing(base: Path, names: list[str]) -> Path | None:
    for n in names:
        p = base / n
        if p.exists():
            return p
    return None


def _load_hero_image(asset_dir: Path, width: int, height: int) -> Gtk.Image:
    candidates = [
        "cover_custom.jpg",
        "cover_custom.png",
        "cover_custom.jpeg",
        "library_hero.jpg",
        "library_hero.png",
        "hero.jpg",
        "hero.png",
        "cover.png",
        "cover.jpg",
        "header.jpg",
        "header.png",
    ]
    p = _first_existing(asset_dir, candidates)
    if not p:
        return Gtk.Image.new_from_icon_name("image-x-generic", Gtk.IconSize.DIALOG)
    try:
        pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(p), width, height, True)
        return Gtk.Image.new_from_pixbuf(pix)
    except Exception:  # noqa: BLE001
        return Gtk.Image.new_from_icon_name("image-x-generic", Gtk.IconSize.DIALOG)


def _install_custom_cover(source: Path, asset_dir: Path) -> Path:
    asset_dir.mkdir(parents=True, exist_ok=True)
    destination = asset_dir / "cover_custom.png"
    temporary = asset_dir / ".cover_custom.png.tmp"
    try:
        pixbuf = GdkPixbuf.Pixbuf.new_from_file(str(source))
        scaled = pixbuf.scale_simple(600, 900, GdkPixbuf.InterpType.BILINEAR)
        if scaled is None:
            raise ValueError("Could not scale the selected image.")
        scaled.savev(str(temporary), "png", [], [])
        temporary.replace(destination)
        for old_name in ["cover_custom.jpg", "cover_custom.jpeg"]:
            (asset_dir / old_name).unlink(missing_ok=True)
        return destination
    finally:
        temporary.unlink(missing_ok=True)


def _generate_local_cover(game: GameEntry) -> Path:
    game.visual.asset_dir.mkdir(parents=True, exist_ok=True)
    destination = game.visual.asset_dir / "cover.png"
    source = first_cover_source(game.visual.asset_dir)
    if source:
        pixbuf = GdkPixbuf.Pixbuf.new_from_file(str(source))
        scaled = pixbuf.scale_simple(600, 900, GdkPixbuf.InterpType.BILINEAR)
        if scaled is None:
            raise ValueError(f"Could not scale cover source: {source}")
    else:
        scaled = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 600, 900)
        color = Gdk.RGBA()
        if game.visual.accent and color.parse(game.visual.accent):
            red = int(max(0.0, min(1.0, color.red)) * 255)
            green = int(max(0.0, min(1.0, color.green)) * 255)
            blue = int(max(0.0, min(1.0, color.blue)) * 255)
            scaled.fill((red << 24) | (green << 16) | (blue << 8) | 255)
        else:
            scaled.fill(0x22242FFF)
    temporary = game.visual.asset_dir / ".cover.png.tmp"
    try:
        scaled.savev(str(temporary), "png", [], [])
        temporary.replace(destination)
        return destination
    finally:
        temporary.unlink(missing_ok=True)


def _exists_any(asset_dir: Path, names: list[str]) -> bool:
    for n in names:
        if (asset_dir / n).exists():
            return True
    return False


def _assets_hint(game: GameEntry, *, style: str | None = None) -> str:
    style_norm = (style if style is not None else (game.visual.style or "phone_icon")).strip().lower()

    # Canonical names that we recommend users edit.
    icon_ok = _exists_any(game.visual.asset_dir, ["icon.png", "icon.jpg", "logo.png"])
    cover_ok = _exists_any(
        game.visual.asset_dir,
        ["cover_custom.png", "cover_custom.jpg", "cover.jpg", "cover.png", "library_600x900.jpg"],
    )
    label_ok = _exists_any(game.visual.asset_dir, ["cartridge_label.jpg", "cartridge_label.png", "header.jpg"])
    hero_ok = _exists_any(game.visual.asset_dir, ["library_hero.jpg", "hero.jpg", "hero.png"])

    parts: list[str] = []
    parts.append(f"icon={'ok' if icon_ok else 'missing'}")
    parts.append(f"cover={'ok' if cover_ok else 'missing'}")

    if style_norm in {"gb_cartridge", "switch_cartridge"}:
        parts.append(f"label={'ok' if label_ok else 'missing'}")
    if hero_ok:
        parts.append("hero=ok")

    return "Assets: " + ", ".join(parts) + "  (right-click tile → Open Assets Folder)"


def _open_path(path: Path) -> None:
    uri = ""
    try:
        uri = path.resolve().as_uri()
    except Exception:
        uri = ""

    # Prefer Gio for better integration on some desktops.
    try:
        if uri:
            Gio.AppInfo.launch_default_for_uri(uri, None)
            return
    except Exception:
        pass

    try:
        subprocess.Popen(["xdg-open", str(path)])
    except Exception:
        raise


def _set_window_icon(win: Gtk.Window, *, base_dir: Path) -> None:
    try:
        theme = Gtk.IconTheme.get_default()
        if theme and theme.has_icon(_APP_ICON_NAME):
            win.set_icon_name(_APP_ICON_NAME)
            Gtk.Window.set_default_icon_name(_APP_ICON_NAME)
            return
    except Exception:
        pass

    # Fallback for repo/dev runs where the icon isn't installed into the icon theme.
    try:
        icon_path = base_dir / "assets" / "styles" / "app-icon.svg"
        if icon_path.exists():
            win.set_icon_from_file(str(icon_path))
    except Exception:
        pass


def run_gtk_app(cfg: HubConfig) -> int:
    cache_home = Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache")))
    log_dir = cache_home / "linux-game-cosmetics-hub"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "ui.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(log_path, encoding="utf-8")],
    )
    log = logging.getLogger("cosmetic_hub.ui")
    log.info("Starting UI (config=%s)", cfg.config_path)

    _load_css(_CSS)

    win = Gtk.Window(title=cfg.title)
    _set_window_icon(win, base_dir=cfg.base_dir)
    win.set_focus_on_map(True)
    win.set_resizable(True)
    win.set_default_size(1060, 700)
    win.get_style_context().add_class("hub-window")

    state: HubState = load_state()

    def is_favorite(game: GameEntry) -> bool:
        if game.id in state.favorites_override:
            return bool(state.favorites_override[game.id])
        return bool(game.favorite)

    def effective_style(game: GameEntry) -> str:
        return state.style_override.get(game.id, game.visual.style)

    def effective_subtitle(game: GameEntry) -> str | None:
        return state.subtitle_override.get(game.id, game.visual.subtitle)

    def effective_tags(game: GameEntry) -> list[str] | None:
        if game.id in state.tags_override:
            return state.tags_override[game.id]
        return game.tags

    def effective_category(game: GameEntry) -> str | None:
        return state.category_override.get(game.id, game.category)

    def effective_description(game: GameEntry) -> str | None:
        return state.description_override.get(game.id, game.description)

    def _normalize_description(raw: str) -> str:
        return " ".join(raw.split()).strip()

    def _generated_description(game: GameEntry) -> str | None:
        name = game.name.strip()
        if not name:
            return None

        lower = name.lower()
        category = (effective_category(game) or "").strip()
        subtitle = (effective_subtitle(game) or "").strip()
        style = (effective_style(game) or "phone_icon").strip()
        launch_kind = game.launch.kind

        known: dict[str, str] = {
            "minecraft dungeons": "an action-adventure dungeon crawler set in the Minecraft universe",
            "minecraft dungeons ultimate edition soundtrack": "the soundtrack companion release for Minecraft Dungeons Ultimate Edition",
            "emudeck": "a setup and launcher package for managing emulators on Linux handheld-style installs",
            "dolphin xbox-friendly": "a tuned launcher profile for the Dolphin emulator with controller-friendly defaults",
            "prism launcher": "a multi-instance Minecraft launcher focused on mods and custom profiles",
            "betacraft launcher": "a launcher for older and beta-era Minecraft builds",
            "minecraft beta 1.7.3 server (betacraft)": "a server entry for playing Minecraft Beta 1.7.3 through BetaCraft",
            "clone hero": "a rhythm game focused on guitar-style note highways and song libraries",
        }

        base = known.get(lower)
        if base is None:
            if "launcher" in lower:
                base = "a launcher entry curated for the hub"
            elif "server" in lower:
                base = "a server entry curated for the hub"
            elif "soundtrack" in lower:
                base = "a companion soundtrack release for the main game"
            else:
                base = f"a curated entry for {name}"

        launch_text = {
            "steam": "Steam",
            "desktop": "an installed desktop launcher",
            "exec": "a local executable",
        }.get(launch_kind, launch_kind)
        style_text = {
            "phone_icon": "phone-icon tile styling",
            "gb_cartridge": "cartridge styling",
            "switch_cartridge": "switch-style cartridge styling",
        }.get(style, style)

        parts = [f"{name} is {base}."]
        if category and category.lower() != "none":
            parts.append(f"It is filed under {category}.")
        if subtitle:
            parts.append(f"Subtitle: {subtitle}.")
        parts.append(f"It launches via {launch_text} and uses {style_text}.")
        return " ".join(parts)

    def _set_game_description(game: GameEntry, text: str | None) -> None:
        cleaned = _normalize_description(text or "")
        base_description = (game.description or "").strip()
        if not cleaned or cleaned == base_description:
            state.description_override.pop(game.id, None)
        else:
            state.description_override[game.id] = cleaned
        save_state(state)

    def _prompt_description(game: GameEntry, *, initial_text: str = "") -> str | None:
        dialog = Gtk.Dialog(
            title=f"Description for {game.name}",
            transient_for=win,
            modal=True,
        )
        dialog.add_buttons(
            Gtk.STOCK_CANCEL,
            Gtk.ResponseType.CANCEL,
            Gtk.STOCK_OK,
            Gtk.ResponseType.OK,
        )
        dialog.set_default_response(Gtk.ResponseType.OK)
        dialog.set_default_size(640, 360)

        area = dialog.get_content_area()
        area.set_spacing(8)

        title = Gtk.Label(label=f"Add a description for {game.name}")
        title.get_style_context().add_class("title")
        title.set_xalign(0.0)

        hint = Gtk.Label(label="Use this when the generator does not produce something useful.")
        hint.get_style_context().add_class("subtitle")
        hint.set_xalign(0.0)
        hint.set_line_wrap(True)

        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        sc.set_hexpand(True)
        sc.set_vexpand(True)

        text_view = Gtk.TextView()
        text_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        text_view.get_buffer().set_text(initial_text)
        sc.add(text_view)

        area.pack_start(title, False, False, 0)
        area.pack_start(hint, False, False, 0)
        area.pack_start(sc, True, True, 0)

        dialog.show_all()
        response = dialog.run()
        result: str | None = None
        if response == Gtk.ResponseType.OK:
            buf = text_view.get_buffer()
            start = buf.get_start_iter()
            end = buf.get_end_iter()
            result = buf.get_text(start, end, True)
        dialog.destroy()
        if result is None:
            return None
        cleaned = _normalize_description(result)
        return cleaned or None

    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    outer.set_border_width(10)

    header_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    header_title = Gtk.Label(label=cfg.title)
    header_title.get_style_context().add_class("title")
    header_title.set_xalign(0.0)
    header_sub = Gtk.Label(label=str(cfg.config_path))
    header_sub.get_style_context().add_class("subtitle")
    header_sub.set_xalign(0.0)
    header_box.pack_start(header_title, False, False, 0)
    header_box.pack_start(header_sub, False, False, 0)
    outer.pack_start(header_box, False, False, 0)

    top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    search = Gtk.Entry()
    search.set_placeholder_text("Search Hub items…")
    search.get_style_context().add_class("search-entry")
    top.pack_start(search, True, True, 0)

    sort_combo = Gtk.ComboBoxText()
    sort_combo.get_style_context().add_class("pill")
    sort_combo.append_text("Favorites → Name")
    sort_combo.append_text("Name (A→Z)")
    sort_combo.append_text("Style → Name")
    sort_combo.set_active(0)
    top.pack_start(sort_combo, False, False, 0)

    curate_toggle = Gtk.ToggleButton(label="Curate")
    curate_toggle.get_style_context().add_class("pill")
    curate_toggle.set_focus_on_click(False)
    top.pack_start(curate_toggle, False, False, 0)

    library_btn = Gtk.Button(label="Manage Library…")
    library_btn.get_style_context().add_class("pill")
    library_btn.set_focus_on_click(False)
    top.pack_start(library_btn, False, False, 0)

    edit_config_btn = Gtk.Button(label="Open Config")
    edit_config_btn.get_style_context().add_class("pill")
    edit_config_btn.set_focus_on_click(False)
    edit_config_btn.connect("clicked", lambda *_a: _open_path_ui(cfg.config_path, what="config"))
    top.pack_start(edit_config_btn, False, False, 0)

    refresh_btn = Gtk.Button(label="Refresh")
    refresh_btn.get_style_context().add_class("pill")
    refresh_btn.set_focus_on_click(False)
    top.pack_start(refresh_btn, False, False, 0)

    tools = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

    description_btn = Gtk.Button(label="Describe")
    description_btn.get_style_context().add_class("pill")
    description_btn.set_focus_on_click(False)
    tools.pack_start(description_btn, False, False, 0)

    add_description_btn = Gtk.Button(label="Add Description…")
    add_description_btn.get_style_context().add_class("pill")
    add_description_btn.set_focus_on_click(False)
    tools.pack_start(add_description_btn, False, False, 0)

    photos_btn = Gtk.Button(label="Update Photos")
    photos_btn.get_style_context().add_class("pill")
    photos_btn.set_focus_on_click(False)
    tools.pack_start(photos_btn, False, False, 0)

    gen_btn = Gtk.Button(label="Generate Covers (Online)")
    gen_btn.get_style_context().add_class("pill")
    gen_btn.set_focus_on_click(False)
    tools.pack_start(gen_btn, False, False, 0)

    outer.pack_start(top, False, False, 0)
    outer.pack_start(tools, False, False, 0)

    status_line = Gtk.Label(
        label="Shortcuts: Ctrl+F search • Enter launch • Double-click tile launch • F favorite • Ctrl+R refresh • Ctrl+Shift+S export"
    )
    status_line.get_style_context().add_class("status")
    status_line.set_xalign(0.0)
    outer.pack_start(status_line, False, False, 0)

    def _open_path_ui(path: Path, *, what: str) -> None:
        status_line.set_text(f"Opening {what}: {path}")
        try:
            log.info("Open %s: %s", what, path)
            _open_path(path)
        except Exception as exc:  # noqa: BLE001
            log.exception("Open %s failed: %s", what, path)
            status_line.set_text(f"Open {what} failed: {exc!r}")
            _show_error(win, f"Open {what} failed", f"{path}\n\n{exc!r}")

    scroller = Gtk.ScrolledWindow()
    scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

    flow = Gtk.FlowBox()
    flow.set_valign(Gtk.Align.START)
    # BROWSE prevents "unselecting everything" via clicks in some cases.
    flow.set_selection_mode(Gtk.SelectionMode.BROWSE)
    # Double-click activates (launches). Single-click should only select.
    flow.set_activate_on_single_click(False)
    flow.set_homogeneous(True)
    flow.set_row_spacing(12)
    flow.set_column_spacing(12)
    flow.set_max_children_per_line(6)
    flow.set_min_children_per_line(1)

    details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    details.get_style_context().add_class("details")

    hero_frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    hero_frame.get_style_context().add_class("details-hero")
    hero = _load_hero_image(Path("."), 360, 160)
    hero_frame.pack_start(hero, True, True, 0)

    focus_line = Gtk.Label(label="NOW FOCUSED")
    focus_line.get_style_context().add_class("details-focus")
    focus_line.set_xalign(0.0)

    details_title = Gtk.Label(label="Select an item")
    details_title.get_style_context().add_class("details-title")
    details_title.set_xalign(0.0)
    details_meta = Gtk.Label(label="Tip: double-click a tile to launch.")
    details_meta.get_style_context().add_class("details-meta")
    details_meta.set_xalign(0.0)
    details_meta.set_line_wrap(True)

    description_line = Gtk.Label(label="")
    description_line.get_style_context().add_class("details-meta")
    description_line.set_xalign(0.0)
    description_line.set_line_wrap(True)

    tag_line = Gtk.Label(label="")
    tag_line.get_style_context().add_class("details-meta")
    tag_line.set_xalign(0.0)

    category_line = Gtk.Label(label="")
    category_line.get_style_context().add_class("details-meta")
    category_line.set_xalign(0.0)

    assets_line = Gtk.Label(label="")
    assets_line.get_style_context().add_class("details-meta")
    assets_line.set_xalign(0.0)

    detail_rail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    detail_rail.pack_start(focus_line, False, False, 0)
    detail_rail.pack_start(details_title, False, False, 0)
    detail_rail.pack_start(details_meta, False, False, 0)
    detail_rail.pack_start(description_line, False, False, 0)
    detail_rail.pack_start(tag_line, False, False, 0)
    detail_rail.pack_start(category_line, False, False, 0)
    detail_rail.pack_start(assets_line, False, False, 0)

    curate_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

    curate_fav = Gtk.CheckButton(label="Favorite")
    curate_style = Gtk.ComboBoxText()
    for opt in ["phone_icon", "gb_cartridge", "switch_cartridge"]:
        curate_style.append_text(opt)
    curate_style.set_active(0)

    curate_subtitle = Gtk.Entry()
    curate_subtitle.set_placeholder_text("Subtitle (optional)")
    curate_subtitle.get_style_context().add_class("search-entry")

    curate_tags = Gtk.Entry()
    curate_tags.set_placeholder_text("Tags (comma-separated)")
    curate_tags.get_style_context().add_class("search-entry")

    curate_category = Gtk.ComboBoxText()
    curate_category.append_text("none")

    export_btn = Gtk.Button(label="Export Curated Config")
    clear_btn = Gtk.Button(label="Clear Overrides (This Game)")
    curate_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    curate_actions.pack_start(export_btn, False, False, 0)
    curate_actions.pack_start(clear_btn, False, False, 0)

    curate_box.pack_start(curate_fav, False, False, 0)
    curate_box.pack_start(curate_style, False, False, 0)
    curate_box.pack_start(curate_subtitle, False, False, 0)
    curate_box.pack_start(curate_tags, False, False, 0)
    curate_box.pack_start(curate_category, False, False, 0)
    curate_box.pack_start(curate_actions, False, False, 0)
    curate_box.set_visible(False)

    btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    launch_btn = Gtk.Button(label="Launch")
    launch_btn.set_focus_on_click(False)
    open_assets_btn = Gtk.Button(label="Open Assets Folder")
    open_assets_btn.set_focus_on_click(False)
    upload_cover_btn = Gtk.Button(label="Upload Cover…")
    upload_cover_btn.set_focus_on_click(False)
    manage_item_btn = Gtk.Button(label="Edit / Remove…")
    manage_item_btn.set_focus_on_click(False)
    btn_row.pack_start(launch_btn, False, False, 0)
    btn_row.pack_start(open_assets_btn, False, False, 0)
    btn_row.pack_start(upload_cover_btn, False, False, 0)
    btn_row.pack_start(manage_item_btn, False, False, 0)

    detail_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    detail_top.pack_start(hero_frame, True, True, 0)
    detail_top.pack_start(detail_rail, True, True, 0)

    details.pack_start(detail_top, False, False, 0)
    details.pack_start(curate_box, False, False, 0)
    details.pack_end(btn_row, False, False, 0)

    paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
    paned.set_wide_handle(True)
    paned.pack1(scroller, resize=True, shrink=True)
    paned.pack2(details, resize=True, shrink=True)

    # Shelves (collections)
    sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    sidebar.set_size_request(190, -1)

    category_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    category_panel.get_style_context().add_class("category-panel")
    category_title = Gtk.Label(label="Categories")
    category_title.get_style_context().add_class("category-panel-title")
    category_title.set_xalign(0.0)
    category_status = Gtk.Label(label="Browse included content and app groupings.")
    category_status.get_style_context().add_class("category-panel-subtitle")
    category_status.set_xalign(0.0)
    category_status.set_line_wrap(True)
    category_flow = Gtk.FlowBox()
    category_flow.set_selection_mode(Gtk.SelectionMode.NONE)
    category_flow.set_valign(Gtk.Align.START)
    category_flow.set_row_spacing(6)
    category_flow.set_column_spacing(6)
    category_flow.set_max_children_per_line(2)
    category_flow.set_min_children_per_line(1)
    category_panel.pack_start(category_title, False, False, 0)
    category_panel.pack_start(category_status, False, False, 0)
    category_panel.pack_start(category_flow, False, False, 0)

    shelves = Gtk.ListBox()
    shelves.set_selection_mode(Gtk.SelectionMode.SINGLE)
    shelves.get_style_context().add_class("sidebar")
    shelves.set_size_request(190, -1)

    shelf_key: dict[str, str] = {"key": "all"}
    category_buttons: dict[str, Gtk.Button] = {}
    category_counts: dict[str, int] = {}

    def _add_shelf_row(key: str, label: str, *, is_header: bool = False) -> Gtk.ListBoxRow:
        row = Gtk.ListBoxRow()
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        box.get_style_context().add_class("sidebar-row")
        lab = Gtk.Label(label=label)
        lab.set_xalign(0.0)
        if is_header:
            lab.get_style_context().add_class("title")
        box.pack_start(lab, True, True, 0)
        row.add(box)
        shelves.add(row)
        setattr(row, "_shelf_key", key)
        return row

    def _clear_container_children(widget: Gtk.Container) -> None:
        for child in widget.get_children():
            widget.remove(child)

    def _collect_effective_tags() -> set[str]:
        out: set[str] = set()
        for g in cfg.games:
            tags = effective_tags(g)
            if not tags:
                continue
            for t in tags:
                if t.strip():
                    out.add(t.strip())
        return out

    def _collect_effective_categories() -> set[str]:
        out: set[str] = set()
        for g in cfg.games:
            category = effective_category(g)
            if category and category.strip():
                out.add(category.strip())
        return out

    def _collect_category_counts() -> dict[str, int]:
        counts: dict[str, int] = {}
        for g in cfg.games:
            category = (effective_category(g) or "none").strip() or "none"
            counts[category] = counts.get(category, 0) + 1
        return counts

    def _make_category_chip(key: str, label: str, count: int) -> Gtk.FlowBoxChild:
        btn = Gtk.Button()
        btn.set_focus_on_click(False)
        btn.get_style_context().add_class("category-chip")
        btn.get_style_context().add_class("flat")
        btn.set_relief(Gtk.ReliefStyle.NONE)
        btn.set_hexpand(True)
        btn.set_always_show_image(False)
        btn.set_tooltip_text(f"Filter by category: {label}")

        shell = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        shell.get_style_context().add_class("category-chip-shell")
        stripe = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        stripe.get_style_context().add_class("category-chip-stripe")
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        body.get_style_context().add_class("category-chip-body")
        name = Gtk.Label(label=label)
        name.get_style_context().add_class("category-chip-name")
        name.set_xalign(0.0)
        name.set_line_wrap(True)
        count_lab = Gtk.Label(label=f"{count} item{'s' if count != 1 else ''}")
        count_lab.get_style_context().add_class("category-chip-count")
        count_lab.set_xalign(0.0)
        body.pack_start(name, False, False, 0)
        body.pack_start(count_lab, False, False, 0)
        shell.pack_start(stripe, False, False, 0)
        shell.pack_start(body, True, True, 0)
        btn.add(shell)
        setattr(btn, "_category_key", key)
        btn.connect("clicked", lambda b: _on_category_chip_clicked(b))

        child = Gtk.FlowBoxChild()
        child.add(btn)
        return child

    def _sync_category_chip_state() -> None:
        active_key = shelf_key["key"]
        active_category = active_key.removeprefix("category:") if active_key.startswith("category:") else None
        for btn in category_buttons.values():
            key = getattr(btn, "_category_key", "")
            active = active_category is not None and key == active_category
            ctx = btn.get_style_context()
            if active:
                ctx.add_class("category-chip-active")
            else:
                ctx.remove_class("category-chip-active")

        if active_category is None:
            category_status.set_text("No category filter active. Choose a category to narrow the list.")
        else:
            count = category_counts.get(active_category, 0)
            if active_category == "none":
                category_status.set_text(f"Showing uncategorized items ({count}).")
            else:
                category_status.set_text(f"Showing {active_category} ({count}).")

    def _on_category_chip_clicked(btn: Gtk.Button) -> None:
        if not isinstance(btn, Gtk.Button):
            return
        key = getattr(btn, "_category_key", "")
        if not key:
            return
        shelf_key["key"] = f"category:{key}"
        try:
            shelves.unselect_all()
        except Exception:
            pass
        _apply_filter()
        _sync_category_chip_state()

    def _rebuild_category_options() -> None:
        current = effective_category(selected["game"]) if selected["game"] else None
        counts = _collect_category_counts()
        categories = sorted([c for c in counts.keys() if c != "none"], key=lambda s: s.lower())
        curate_category.handler_block_by_func(_apply_curate_category)
        try:
            curate_category.remove_all()
            curate_category.append_text("none")
            for c in categories:
                curate_category.append_text(c)
            desired = current or "none"
            idx = 0
            for i, c in enumerate(["none", *categories]):
                if c == desired:
                    idx = i
                    break
            curate_category.set_active(idx)
        finally:
            curate_category.handler_unblock_by_func(_apply_curate_category)

        category_counts.clear()
        category_counts.update(counts)
        category_buttons.clear()
        _clear_container_children(category_flow)
        none_count = counts.get("none", 0)
        category_flow.add(_make_category_chip("none", "none", none_count))
        for c in categories:
            category_flow.add(_make_category_chip(c, c, counts.get(c, 0)))
            child = category_flow.get_children()[-1]
            btn = child.get_child()
            if isinstance(btn, Gtk.Button):
                category_buttons[c] = btn
        # `none` is always available as a fallback.
        none_child = category_flow.get_children()[0]
        none_btn = none_child.get_child()
        if isinstance(none_btn, Gtk.Button):
            category_buttons["none"] = none_btn
        category_flow.show_all()
        _sync_category_chip_state()

    def _is_toolish_steam_entry(game: GameEntry) -> bool:
        if game.launch.kind != "steam":
            return False
        n = game.name.strip().lower()
        return n.startswith("steam linux runtime") or n.startswith("proton ") or n.startswith("steamworks common redistributables")

    def _rebuild_shelves() -> None:
        active = shelf_key["key"]
        for child in shelves.get_children():
            shelves.remove(child)

        rows_by_key: dict[str, Gtk.ListBoxRow] = {}
        rows_by_key["all"] = _add_shelf_row("all", "All Items")
        rows_by_key["favorites"] = _add_shelf_row("favorites", "Favorites")
        rows_by_key["steam"] = _add_shelf_row("steam", "Steam")
        rows_by_key["nonsteam"] = _add_shelf_row("nonsteam", "Non‑Steam")
        if any(_is_toolish_steam_entry(g) for g in cfg.games):
            rows_by_key["tools"] = _add_shelf_row("tools", "Tools (Steam)")

        tags = _collect_effective_tags()
        if tags:
            rows_by_key["__tags_header__"] = _add_shelf_row("__tags_header__", "Tags", is_header=True)
            for t in sorted(tags, key=lambda s: s.lower()):
                rows_by_key[f"tag:{t}"] = _add_shelf_row(f"tag:{t}", f"#{t}")

        shelves.show_all()
        if active in rows_by_key and active != "__tags_header__":
            shelves.select_row(rows_by_key[active])
        else:
            shelf_key["key"] = "all"
            shelves.select_row(rows_by_key["all"])

    _rebuild_shelves()

    main_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    sidebar.pack_start(category_panel, False, False, 0)
    sidebar.pack_start(shelves, True, True, 0)
    main_row.pack_start(sidebar, False, False, 0)
    main_row.pack_start(paned, True, True, 0)
    outer.pack_start(main_row, True, True, 0)

    def _passes_filter(game: GameEntry) -> bool:
        # shelf filter
        active_key = shelf_key["key"]

        if active_key == "__tags_header__":
            return False

        if active_key == "favorites" and not is_favorite(game):
            return False
        if active_key == "steam" and (game.launch.kind != "steam" or _is_toolish_steam_entry(game)):
            return False
        if active_key == "nonsteam" and game.launch.kind == "steam":
            return False
        if active_key == "tools" and not _is_toolish_steam_entry(game):
            return False
        if isinstance(active_key, str) and active_key.startswith("category:"):
            category = effective_category(game) or "none"
            wanted = active_key.removeprefix("category:")
            if category != wanted:
                return False
        if isinstance(active_key, str) and active_key.startswith("tag:"):
            tag = active_key.removeprefix("tag:")
            tags = effective_tags(game)
            if not (tags and tag in tags):
                return False

        q = search.get_text().strip().lower()
        if not q:
            pass
        else:
            if not (q in game.name.lower() or q in game.id.lower()):
                return False
        return True

    def _launch_selected(game: GameEntry) -> None:
        result = launch_game(game)
        status_line.set_text(result.message if result.ok else f"Launch failed: {result.message}")
        if not result.ok:
            _show_error(win, f"Launch failed: {game.name}", result.message)

    def _sort_key(game: GameEntry) -> tuple:
        mode = sort_combo.get_active()
        if mode == 1:
            return (game.name.lower(), game.id)
        if mode == 2:
            return ((effective_style(game) or "").lower(), game.name.lower(), game.id)
        # default: favorites first
        return (0 if is_favorite(game) else 1, game.name.lower(), game.id)

    games_sorted = sorted(cfg.games, key=_sort_key)

    def _select_game_by_id(game_id: str) -> None:
        for child in flow.get_children():
            if not isinstance(child, Gtk.FlowBoxChild):
                continue
            game = getattr(child, "_cosmetic_game", None)
            if game and game.id == game_id:
                flow.select_child(child)
                return

    def _update_details(game: GameEntry | None) -> None:
        nonlocal hero
        if not game:
            focus_line.set_text("NOW FOCUSED")
            hero_frame.get_style_context().remove_class("details-hero-selected")
            details_title.set_text("Select an item")
            details_meta.set_text("Tip: double-click a tile to launch.")
            description_line.set_text("")
            tag_line.set_text("")
            category_line.set_text("")
            assets_line.set_text("")
            open_assets_btn.set_sensitive(False)
            launch_btn.set_sensitive(False)
            upload_cover_btn.set_sensitive(False)
            manage_item_btn.set_sensitive(False)
            new_hero = _load_hero_image(Path("."), 360, 160)
        else:
            star = "★ " if is_favorite(game) else ""
            focus_line.set_text(f"NOW FOCUSED  {game.name.upper()}")
            hero_frame.get_style_context().add_class("details-hero-selected")
            details_title.set_text(f"{star}{game.name}")
            parts: list[str] = []
            parts.append(f"Kind: {game.launch.kind}")
            parts.append(f"Style: {effective_style(game)}")
            subtitle = effective_subtitle(game)
            if subtitle:
                parts.append(f"Subtitle: {subtitle}")
            parts.append(f"ID: {game.id}")
            details_meta.set_text(" • ".join(parts))
            desc = effective_description(game)
            if desc:
                description_line.set_text("Description: " + desc)
            else:
                description_line.set_text("Description: none yet. Use Describe or Add Description.")
            tags = effective_tags(game)
            if tags:
                tag_line.set_text("Tags: " + ", ".join(tags))
            else:
                tag_line.set_text("")
            category_line.set_text("Category: " + (effective_category(game) or "none"))
            assets_line.set_text(_assets_hint(game, style=effective_style(game)))
            open_assets_btn.set_sensitive(True)
            launch_btn.set_sensitive(True)
            upload_cover_btn.set_sensitive(True)
            manage_item_btn.set_sensitive(True)
            new_hero = _load_hero_image(game.visual.asset_dir, 360, 160)

        hero_frame.remove(hero)
        hero = new_hero
        hero_frame.pack_start(hero, True, True, 0)
        hero_frame.show_all()

    selected: dict[str, GameEntry | None] = {"game": None}
    rebuilding: dict[str, bool] = {"active": False}

    def _on_launch_clicked(_btn: Gtk.Button) -> None:
        if not selected["game"]:
            status_line.set_text("Select an item first (single-click a tile).")
            return
        status_line.set_text(f"Launching: {selected['game'].name} …")
        log.info("Launch clicked: %s (%s)", selected["game"].name, selected["game"].id)
        _launch_selected(selected["game"])

    def _on_open_assets(_btn: Gtk.Button) -> None:
        if not selected["game"]:
            status_line.set_text("Select an item first (single-click a tile).")
            return
        _open_path_ui(selected["game"].visual.asset_dir, what="assets folder")

    def _on_upload_cover(_btn: Gtk.Button) -> None:
        try:
            game = selected["game"]
            if not game:
                status_line.set_text("Select an item first (single-click a tile).")
                return

            log.info("Upload cover clicked: %s (%s)", game.name, game.id)
            status_line.set_text("Choose a cover image…")

            dialog = Gtk.FileChooserDialog(
                title=f"Select cover image for {game.name}",
                parent=win,
                action=Gtk.FileChooserAction.OPEN,
            )
            dialog.add_buttons(
                Gtk.STOCK_CANCEL,
                Gtk.ResponseType.CANCEL,
                Gtk.STOCK_OPEN,
                Gtk.ResponseType.OK,
            )
            dialog.set_modal(True)
            dialog.set_transient_for(win)

            filt = Gtk.FileFilter()
            filt.set_name("Images")
            for pat in ["*.png", "*.jpg", "*.jpeg", "*.webp", "*.bmp"]:
                filt.add_pattern(pat)
            dialog.add_filter(filt)

            resp = dialog.run()
            filename = dialog.get_filename() if resp == Gtk.ResponseType.OK else None
            dialog.destroy()
            if not filename:
                status_line.set_text("Upload cover canceled.")
                return

            src = Path(filename)
            log.info("Upload cover selected: %s", src)
            try:
                out_path = _install_custom_cover(src, game.visual.asset_dir)
                status_line.set_text(f"Cover set: {game.name}")
                log.info("Cover set: %s -> %s", game.id, out_path)
                _refresh_photos()
                if selected["game"]:
                    _update_details(selected["game"])
            except Exception as exc:  # noqa: BLE001
                log.exception("Cover upload failed: %s", game.id)
                _show_error(win, "Cover upload failed", f"{src}\n→ {out_path}\n\n{exc!r}")
        except Exception as exc:  # noqa: BLE001
            log.exception("Upload cover handler crashed: %r", exc)
            _show_error(win, "Upload cover failed", repr(exc))

    def _log_button_event(name: str, event: Gdk.EventButton) -> None:
        try:
            log.info(
                "%s event: type=%s button=%s state=%s selected=%s",
                name,
                getattr(event, "type", None),
                getattr(event, "button", None),
                getattr(event, "state", None),
                selected["game"].id if selected["game"] else None,
            )
        except Exception:
            pass

    launch_btn.connect("button-press-event", lambda _w, e: (_log_button_event("launch_btn press", e), False)[1])
    launch_btn.connect("button-release-event", lambda _w, e: (_log_button_event("launch_btn release", e), False)[1])
    open_assets_btn.connect("button-press-event", lambda _w, e: (_log_button_event("assets_btn press", e), False)[1])
    open_assets_btn.connect(
        "button-release-event", lambda _w, e: (_log_button_event("assets_btn release", e), False)[1]
    )

    launch_btn.connect("clicked", _on_launch_clicked)
    open_assets_btn.connect("clicked", _on_open_assets)
    upload_cover_btn.connect("clicked", _on_upload_cover)
    open_assets_btn.set_sensitive(False)
    launch_btn.set_sensitive(False)
    upload_cover_btn.set_sensitive(False)
    manage_item_btn.set_sensitive(False)

    for game in games_sorted:
        child = Gtk.FlowBoxChild()
        child.add(build_game_widget(game, style=effective_style(game), subtitle=effective_subtitle(game)))
        setattr(child, "_cosmetic_game", game)
        flow.add(child)

    def _apply_filter(*_args: object) -> None:
        for child in flow.get_children():
            if not isinstance(child, Gtk.FlowBoxChild):
                continue
            game = getattr(child, "_cosmetic_game", None)
            child.set_visible(bool(game and _passes_filter(game)))

    search.connect("changed", _apply_filter)
    sort_combo.connect("changed", lambda *_a: _rebuild())

    def _rebuild() -> None:
        nonlocal games_sorted
        # rebuild ordering in FlowBox
        rebuilding["active"] = True
        prior_id = selected["game"].id if selected["game"] else None
        try:
            children = flow.get_children()
            for c in children:
                flow.remove(c)
            games_sorted = sorted(cfg.games, key=_sort_key)
            for game in games_sorted:
                child = Gtk.FlowBoxChild()
                child.add(build_game_widget(game, style=effective_style(game), subtitle=effective_subtitle(game)))
                setattr(child, "_cosmetic_game", game)
                flow.add(child)
            flow.show_all()
            _apply_filter()
            if prior_id:
                GLib.idle_add(lambda: (_select_game_by_id(prior_id), False)[1])
        finally:
            rebuilding["active"] = False

    _apply_filter()

    scroller.add(flow)

    def _refresh_config(preferred_id: str | None = None) -> bool:
        nonlocal cfg, state
        prior_id = preferred_id or (selected["game"].id if selected["game"] else None)
        try:
            cfg = load_hub_config(cfg.config_path)
            # Pick up any external edits to state.json (favorites/style/subtitle/tags)
            state = load_state()
        except Exception as exc:  # noqa: BLE001
            status_line.set_text(f"Refresh failed: {exc!r}")
            _show_error(win, "Refresh failed", str(exc))
            return False

        selected["game"] = next((game for game in cfg.games if game.id == prior_id), None)

        win.set_title(cfg.title)
        header_title.set_text(cfg.title)
        header_sub.set_text(str(cfg.config_path))

        _rebuild_shelves()
        _rebuild_category_options()
        _rebuild()  # rebuild tiles + re-read images from disk

        if prior_id:
            _select_game_by_id(prior_id)
        if not selected["game"]:
            flow.unselect_all()
            _update_details(None)
            _sync_curate_controls(None)
        else:
            # Ensure details panel and buttons reflect the current selection after refresh.
            _update_details(selected["game"])
            _sync_curate_controls(selected["game"])

        status_line.set_text(f"Refreshed: {len(cfg.games)} items (config + state + photos)")
        return True

    refresh_btn.connect("clicked", lambda *_a: _refresh_config())

    def _refresh_photos() -> None:
        # Rebuild widgets so tile images are reloaded from disk.
        _rebuild()
        if selected["game"]:
            _update_details(selected["game"])
            _sync_curate_controls(selected["game"])
        status_line.set_text("Photos updated (reloaded from disk).")

    photos_btn.connect("clicked", lambda *_a: _refresh_photos())

    def _clear_state_for_ids(*entry_ids: str) -> None:
        for entry_id in entry_ids:
            state.favorites_override.pop(entry_id, None)
            state.style_override.pop(entry_id, None)
            state.subtitle_override.pop(entry_id, None)
            state.tags_override.pop(entry_id, None)
            state.category_override.pop(entry_id, None)
            state.description_override.pop(entry_id, None)
        save_state(state)

    def _entry_for_library_editor(game: GameEntry) -> GameEntry:
        visual = replace(
            game.visual,
            style=effective_style(game),
            subtitle=effective_subtitle(game),
        )
        return replace(
            game,
            visual=visual,
            favorite=is_favorite(game),
            tags=effective_tags(game),
            category=effective_category(game),
            description=effective_description(game),
        )

    def _request_online_cover(game: GameEntry) -> None:
        if has_real_cover(game.visual.asset_dir):
            status_line.set_text(f"Existing cover kept for {game.name}.")
            return
        appid = steam_appid_for_entry(game)
        if appid is None:
            status_line.set_text(f"No Steam AppID is available for online art: {game.name}")
            return
        status_line.set_text(f"Fetching online cover for {game.name}…")

        def worker() -> None:
            result = download_steam_cover(appid, game.visual.asset_dir)

            def finish() -> bool:
                if result:
                    status_line.set_text(f"Online cover set: {game.name}")
                    log.info("Online cover set: %s -> %s", game.id, result)
                else:
                    try:
                        if not has_cover(game.visual.asset_dir):
                            _generate_local_cover(game)
                        status_line.set_text(
                            f"Online art was unavailable for {game.name}; kept/generated a local cover."
                        )
                    except Exception as exc:  # noqa: BLE001
                        status_line.set_text(f"Cover generation failed for {game.name}: {exc}")
                _refresh_photos()
                return False

            GLib.idle_add(finish)

        threading.Thread(target=worker, daemon=True).start()

    def _save_library_item(original_id: str | None, result: EditorResult) -> None:
        fresh = load_hub_config(cfg.config_path)
        updated = (
            edit_entry(fresh, original_id, result.entry)
            if original_id is not None
            else add_entry(fresh, result.entry)
        )
        backup = write_hub_config_atomic(updated, create_backup=True)
        _clear_state_for_ids(*(value for value in [original_id, result.entry.id] if value))

        cover_error: Exception | None = None
        if result.cover_source:
            try:
                _install_custom_cover(result.cover_source, result.entry.visual.asset_dir)
            except Exception as exc:  # noqa: BLE001
                cover_error = exc
                log.exception("Library Manager cover install failed for %s", result.entry.id)

        if not _refresh_config(result.entry.id):
            raise RuntimeError("The item was saved, but the refreshed config could not be loaded.")
        action = "Updated" if original_id is not None else "Added"
        status_line.set_text(f"{action}: {result.entry.name} (backup: {backup})")
        if result.fetch_online_cover:
            current = next((game for game in cfg.games if game.id == result.entry.id), result.entry)
            _request_online_cover(current)
        if cover_error:
            _show_error(
                win,
                "Item saved, but cover import failed",
                f"{result.cover_source}\n\n{cover_error}",
            )

    def _remove_library_item(entry: GameEntry, delete_assets: bool) -> None:
        fresh = load_hub_config(cfg.config_path)
        current = next((game for game in fresh.games if game.id == entry.id), None)
        if current is None:
            raise ValueError(f"Item no longer exists: {entry.id}")
        if delete_assets:
            safe, reason = can_remove_asset_dir(fresh, current)
            if not safe:
                raise ValueError(f"Assets were not removed: {reason}")

        updated, removed = remove_entry(fresh, entry.id)
        backup = write_hub_config_atomic(updated, create_backup=True)
        _clear_state_for_ids(entry.id)
        asset_error: Exception | None = None
        if delete_assets and removed.visual.asset_dir.exists():
            try:
                shutil.rmtree(removed.visual.asset_dir)
            except Exception as exc:  # noqa: BLE001
                asset_error = exc
                log.exception("Could not remove Hub assets for %s", removed.id)
        _refresh_config()
        status_line.set_text(f"Removed from Hub: {removed.name} (backup: {backup})")
        if asset_error:
            _show_error(
                win,
                "Item removed; asset cleanup was incomplete",
                f"Could not completely remove {removed.visual.asset_dir}\n\n{asset_error}",
            )

    def _open_library_manager(initial_id: str | None = None) -> None:
        show_library_manager(
            win,
            lambda: cfg,
            _save_library_item,
            _remove_library_item,
            _entry_for_library_editor,
            initial_id,
        )

    library_btn.connect("clicked", lambda *_args: _open_library_manager())
    manage_item_btn.connect(
        "clicked",
        lambda *_args: _open_library_manager(selected["game"].id) if selected["game"] else None,
    )

    def _commit_description(game: GameEntry, text: str | None, *, source: str) -> None:
        _set_game_description(game, text)
        _update_details(game)
        status_line.set_text(f"{source}: description saved for {game.name}")
        log.info("%s description saved for %s (%s)", source, game.name, game.id)

    def _on_describe_clicked(_btn: Gtk.Button) -> None:
        game = selected["game"]
        if not game:
            status_line.set_text("Select an item first (single-click a tile).")
            return
        generated = _generated_description(game)
        if generated:
            _commit_description(game, generated, source="Describe")
            return
        status_line.set_text("No description could be generated. Use Add Description instead.")

    def _on_add_description_clicked(_btn: Gtk.Button) -> None:
        game = selected["game"]
        if not game:
            status_line.set_text("Select an item first (single-click a tile).")
            return
        initial = effective_description(game) or _generated_description(game) or ""
        text = _prompt_description(game, initial_text=initial)
        if text is None:
            status_line.set_text("Add Description canceled.")
            return
        _commit_description(game, text, source="Add Description")

    description_btn.connect("clicked", _on_describe_clicked)
    add_description_btn.connect("clicked", _on_add_description_clicked)

    def _generate_missing_covers() -> None:
        # Creates `cover.png` for games that don't have a cover, using an existing
        # image (icon/header/label) when available, otherwise tries to download
        # official Steam library art (when a Steam appid can be determined), and
        # finally falls back to a solid accent-colored cover. Then refreshes the UI.
        created = 0
        skipped = 0
        downloaded = 0
        failed_download = 0

        # Network downloads can block; do them in a background thread, then do
        # local generation on the GTK thread.
        log.info("Generate covers: start (games=%s)", len(cfg.games))
        gen_btn.set_sensitive(False)
        status_line.set_text("Generate Covers: fetching online art…")

        download_failures: list[str] = []

        def _download_worker() -> None:
            nonlocal downloaded, failed_download
            for game in cfg.games:
                asset_dir = game.visual.asset_dir
                try:
                    asset_dir.mkdir(parents=True, exist_ok=True)
                except Exception:
                    continue

                if has_real_cover(asset_dir):
                    continue

                appid = steam_appid_for_entry(game)
                if appid is None:
                    continue

                log.info("Generate covers: download try %s (%s) appid=%s", game.name, game.id, appid)
                out = download_steam_cover(appid, asset_dir)
                if out is not None:
                    downloaded += 1
                    log.info("Generate covers: download ok %s -> %s", game.id, out)
                else:
                    failed_download += 1
                    download_failures.append(game.id)
                    log.info("Generate covers: download failed %s (appid=%s)", game.id, appid)

            def _finish_on_ui() -> bool:
                nonlocal created, skipped
                status_line.set_text("Generate Covers: generating local fallbacks…")

                for game in cfg.games:
                    asset_dir = game.visual.asset_dir
                    try:
                        asset_dir.mkdir(parents=True, exist_ok=True)
                    except Exception:
                        skipped += 1
                        continue

                    if has_cover(asset_dir):
                        skipped += 1
                        continue

                    try:
                        _generate_local_cover(game)
                        created += 1
                    except Exception as exc:  # noqa: BLE001
                        skipped += 1
                        log.exception("Generate covers: local generation failed for %s: %r", game.id, exc)

                _refresh_photos()
                gen_btn.set_sensitive(True)
                status_line.set_text(
                    f"Generate Covers: downloaded {downloaded}, created {created}, skipped {skipped}, failed_download {failed_download}."
                )
                log.info(
                    "Generate covers: done downloaded=%s created=%s skipped=%s failed_download=%s",
                    downloaded,
                    created,
                    skipped,
                    failed_download,
                )
                return False

            GLib.idle_add(_finish_on_ui)

        threading.Thread(target=_download_worker, daemon=True).start()

    gen_btn.connect("clicked", lambda *_a: _generate_missing_covers())

    def _set_curate_visible() -> None:
        curate_box.set_visible(curate_toggle.get_active() and selected["game"] is not None)
        flow.set_activate_on_single_click(False)

    def _normalize_tags(raw: str) -> list[str]:
        parts = [p.strip() for p in raw.split(",")]
        return [p for p in parts if p]

    def _sync_curate_controls(game: GameEntry | None) -> None:
        if not game:
            curate_fav.set_active(False)
            curate_style.set_active(0)
            curate_subtitle.set_text("")
            curate_tags.set_text("")
            _rebuild_category_options()
            _set_curate_visible()
            return

        curate_fav.set_active(is_favorite(game))
        style = effective_style(game).strip().lower()
        idx = {"phone_icon": 0, "gb_cartridge": 1, "switch_cartridge": 2}.get(style, 0)
        curate_style.set_active(idx)
        curate_subtitle.set_text(effective_subtitle(game) or "")
        curate_tags.set_text(", ".join(effective_tags(game) or []))
        _rebuild_category_options()
        _set_curate_visible()

    def _export_curated() -> None:
        out = cfg.config_path.with_name("games.curated.toml")
        write_curated_config(cfg, state, out)
        status_line.set_text(f"Exported curated config: {out}")
        dialog = Gtk.MessageDialog(
            transient_for=win,
            modal=True,
            message_type=Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.OK,
            text="Curated config exported",
        )
        dialog.format_secondary_text(str(out))
        dialog.run()
        dialog.destroy()

    def _clear_overrides_for_game(game: GameEntry) -> None:
        state.favorites_override.pop(game.id, None)
        state.style_override.pop(game.id, None)
        state.subtitle_override.pop(game.id, None)
        state.tags_override.pop(game.id, None)
        state.category_override.pop(game.id, None)
        state.description_override.pop(game.id, None)
        save_state(state)
        _rebuild_shelves()
        _rebuild()
        _sync_curate_controls(game)
        _update_details(game)

    def _apply_curate_favorite(_btn: Gtk.ToggleButton) -> None:
        game = selected["game"]
        if not game:
            return
        state.favorites_override[game.id] = bool(curate_fav.get_active())
        save_state(state)
        _rebuild_shelves()
        _rebuild()
        _update_details(game)

    def _apply_curate_style(_combo: Gtk.ComboBoxText) -> None:
        game = selected["game"]
        if not game:
            return
        new_style = (curate_style.get_active_text() or "phone_icon").strip()
        if new_style == game.visual.style:
            state.style_override.pop(game.id, None)
        else:
            state.style_override[game.id] = new_style
        save_state(state)
        _rebuild()
        _update_details(game)

    def _apply_curate_subtitle(_entry: Gtk.Entry) -> None:
        game = selected["game"]
        if not game:
            return
        new_sub = curate_subtitle.get_text().strip()
        base_sub = game.visual.subtitle or ""
        if new_sub == base_sub or not new_sub:
            state.subtitle_override.pop(game.id, None)
        else:
            state.subtitle_override[game.id] = new_sub
        save_state(state)
        _rebuild()
        _update_details(game)

    def _apply_curate_tags(_entry: Gtk.Entry) -> None:
        game = selected["game"]
        if not game:
            return
        new_tags = _normalize_tags(curate_tags.get_text())
        base_tags = game.tags or []
        if new_tags == base_tags or not new_tags:
            state.tags_override.pop(game.id, None)
        else:
            state.tags_override[game.id] = new_tags
        save_state(state)
        _rebuild_shelves()
        _rebuild()
        _update_details(game)

    def _apply_curate_category(_combo: Gtk.ComboBoxText) -> None:
        game = selected["game"]
        if not game:
            return
        new_category = (curate_category.get_active_text() or "none").strip()
        base_category = (game.category or "none").strip()
        if not new_category or new_category == "none" or new_category == base_category:
            state.category_override.pop(game.id, None)
        else:
            state.category_override[game.id] = new_category
        save_state(state)
        _rebuild_shelves()
        _rebuild()
        _update_details(game)

    def _on_curate_toggled(*_a: object) -> None:
        log.info("Curate toggled: %s", bool(curate_toggle.get_active()))
        if not selected["game"] and curate_toggle.get_active():
            status_line.set_text("Curate: select an item first.")
        else:
            status_line.set_text(f"Curate: {'on' if curate_toggle.get_active() else 'off'}")
        _set_curate_visible()

    curate_toggle.connect("toggled", _on_curate_toggled)
    curate_fav.connect("toggled", _apply_curate_favorite)
    curate_style.connect("changed", _apply_curate_style)
    curate_subtitle.connect("changed", _apply_curate_subtitle)
    curate_tags.connect("changed", _apply_curate_tags)
    curate_category.connect("changed", _apply_curate_category)
    export_btn.connect("clicked", lambda *_a: _export_curated())
    clear_btn.connect("clicked", lambda *_a: selected["game"] and _clear_overrides_for_game(selected["game"]))  # type: ignore
    _rebuild_category_options()

    def _toggle_favorite(game: GameEntry) -> None:
        current = is_favorite(game)
        state.favorites_override[game.id] = not current
        save_state(state)
        status_line.set_text(f"{'Favorited' if not current else 'Unfavorited'}: {game.name}")
        _rebuild_shelves()
        _rebuild()
        # Refresh details if this is the current selection
        if selected["game"] and selected["game"].id == game.id:
            _update_details(game)

    def _copy_to_clipboard(text: str) -> None:
        try:
            clip = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            clip.set_text(text, -1)
            clip.store()
        except Exception:
            pass

    def _show_context_menu(game: GameEntry, event: Gdk.EventButton) -> None:
        menu = Gtk.Menu()

        fav_label = "Unfavorite" if is_favorite(game) else "Favorite"
        it_fav = Gtk.MenuItem(label=fav_label)
        it_fav.connect("activate", lambda *_a: _toggle_favorite(game))

        it_launch = Gtk.MenuItem(label="Launch")
        it_launch.connect("activate", lambda *_a: _launch_selected(game))

        it_assets = Gtk.MenuItem(label="Open Assets Folder")
        it_assets.connect("activate", lambda *_a: _open_path_ui(game.visual.asset_dir, what="assets folder"))

        it_manage = Gtk.MenuItem(label="Edit / Remove Item…")
        it_manage.connect("activate", lambda *_a: _open_library_manager(game.id))

        it_config = Gtk.MenuItem(label="Open Config")
        it_config.connect("activate", lambda *_a: _open_path_ui(cfg.config_path, what="config"))

        it_copy_id = Gtk.MenuItem(label="Copy Item ID")
        it_copy_id.connect("activate", lambda *_a: _copy_to_clipboard(game.id))

        menu.append(it_launch)
        menu.append(Gtk.SeparatorMenuItem())
        menu.append(it_fav)
        menu.append(it_manage)
        menu.append(it_assets)
        menu.append(it_config)
        menu.append(Gtk.SeparatorMenuItem())
        menu.append(it_copy_id)

        menu.show_all()
        menu.popup_at_pointer(event)

    def _on_child_activated(_flow: Gtk.FlowBox, child: Gtk.FlowBoxChild) -> None:
        game = getattr(child, "_cosmetic_game", None)
        if game:
            log.info("Tile activated: %s (%s)", game.name, game.id)
            _launch_selected(game)

    def _on_selection_changed(_flow: Gtk.FlowBox) -> None:
        # clear visual selection styling
        for child in flow.get_children():
            if not isinstance(child, Gtk.FlowBoxChild):
                continue
            inner = child.get_child()
            if inner:
                inner.get_style_context().remove_class("tile-selected")

        sel = flow.get_selected_children()
        if not sel:
            prior = selected["game"]
            log.info("Selection changed: None (prior=%s, rebuilding=%s)", prior.id if prior else None, rebuilding["active"])
            if rebuilding["active"]:
                # FlowBox can briefly drop selection during rebuild. Keep the prior
                # selection sticky so detail-panel actions (Launch/Upload) remain usable.
                if prior:
                    GLib.idle_add(lambda: (_select_game_by_id(prior.id), False)[1])
                return
            if prior:
                # Keep selection "sticky" so side-panel buttons keep working.
                GLib.idle_add(lambda: (_select_game_by_id(prior.id), False)[1])
            return

        game = getattr(sel[0], "_cosmetic_game", None)
        selected["game"] = game
        log.info("Selection changed: %s", selected["game"].id if selected["game"] else None)
        _update_details(game)
        _sync_curate_controls(game)

        if sel:
            inner = sel[0].get_child()
            if inner:
                inner.get_style_context().add_class("tile-selected")

    flow.connect("child-activated", _on_child_activated)
    flow.connect("selected-children-changed", _on_selection_changed)

    def _on_flow_button_press(_widget: Gtk.Widget, event: Gdk.EventButton) -> bool:
        if event.type != Gdk.EventType.BUTTON_PRESS:
            return False
        if event.button != 3:
            return False
        child = flow.get_child_at_pos(int(event.x), int(event.y))
        if not isinstance(child, Gtk.FlowBoxChild):
            return False
        game = getattr(child, "_cosmetic_game", None)
        if not game:
            return False
        _show_context_menu(game, event)
        return True

    flow.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
    flow.connect("button-press-event", _on_flow_button_press)

    def _on_shelf_selected(_lb: Gtk.ListBox, row: Gtk.ListBoxRow | None) -> None:
        if not row:
            return
        key = getattr(row, "_shelf_key", "all")
        if key == "__tags_header__":
            shelf_key["key"] = "all"
            _rebuild_shelves()
            _sync_category_chip_state()
            return
        shelf_key["key"] = key
        _apply_filter()
        _sync_category_chip_state()

    shelves.connect("row-selected", _on_shelf_selected)

    def _focus_search() -> None:
        search.grab_focus()

    def _on_map_event(*_args: object) -> bool:
        # Some desktop environments/wm focus policies eat the first click on a
        # newly opened window. Grabbing focus on map makes buttons feel responsive.
        GLib.idle_add(lambda: (_focus_search(), False)[1])
        return False

    win.connect("map-event", _on_map_event)

    def _key_press(_widget: Gtk.Widget, event: Gdk.EventKey) -> bool:
        key = Gdk.keyval_name(event.keyval) or ""
        mask = event.state

        ctrl = bool(mask & Gdk.ModifierType.CONTROL_MASK)
        shift = bool(mask & Gdk.ModifierType.SHIFT_MASK)

        if ctrl and key.lower() == "f":
            _focus_search()
            return True

        if key == "Escape":
            search.set_text("")
            return True

        if key in {"Return", "KP_Enter"} and selected["game"]:
            _launch_selected(selected["game"])
            return True

        if key.lower() == "f" and not ctrl and selected["game"]:
            _toggle_favorite(selected["game"])
            return True

        if ctrl and shift and key.lower() == "s":
            _export_curated()
            return True

        if ctrl and key.lower() == "o" and selected["game"]:
            _open_path_ui(selected["game"].visual.asset_dir, what="assets folder")
            return True

        if ctrl and key.lower() == "k":
            _open_path_ui(cfg.config_path, what="config")
            return True

        if ctrl and key.lower() == "r":
            _refresh_config()
            return True

        return False

    win.connect("key-press-event", _key_press)

    win.add(outer)
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()
    return 0
