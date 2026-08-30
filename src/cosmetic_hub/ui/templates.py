from __future__ import annotations

from pathlib import Path
import gi  # type: ignore

gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Pango", "1.0")
gi.require_version("Gdk", "3.0")

from gi.repository import Gdk, GdkPixbuf, Gtk, Pango  # type: ignore  # noqa: E402

from cosmetic_hub.model import GameEntry


def _load_image(path: Path, size: int) -> Gtk.Image | None:
    if not path.exists():
        return None
    try:
        pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), size, size, True)
        return Gtk.Image.new_from_pixbuf(pix)
    except Exception:  # noqa: BLE001
        return None


def _first_existing(base: Path, names: list[str]) -> Path | None:
    for n in names:
        p = base / n
        if p.exists():
            return p
    return None


def _load_any_image(dir_path: Path, names: list[str], size: int) -> Gtk.Image | None:
    p = _first_existing(dir_path, names)
    if not p:
        return None
    return _load_image(p, size)


def _common_tile_container() -> Gtk.Box:
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    box.get_style_context().add_class("game-tile")
    box.set_size_request(212, 244)
    return box


def _subtitle_label(subtitle: str | None) -> Gtk.Label | None:
    if not subtitle:
        return None
    lab = Gtk.Label(label=subtitle)
    lab.get_style_context().add_class("subtitle")
    lab.set_line_wrap(True)
    lab.set_max_width_chars(20)
    lab.set_ellipsize(Pango.EllipsizeMode.END)
    lab.set_xalign(0.0)
    return lab


def _featured_badge() -> Gtk.Label:
    lab = Gtk.Label(label="FEATURED")
    lab.get_style_context().add_class("tile-badge")
    lab.set_xalign(0.0)
    return lab


def _phone_icon(game: GameEntry, subtitle: str | None) -> Gtk.Widget:
    container = _common_tile_container()
    container.pack_start(_featured_badge(), False, False, 0)

    frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    frame.get_style_context().add_class("phone-icon-frame")

    image = _load_any_image(
        game.visual.asset_dir,
        [
            "cover_custom.png",
            "cover_custom.jpg",
            "cover_custom.jpeg",
            "icon_custom.png",
            "icon_custom.jpg",
            "icon.png",
            "icon.jpg",
            "icon.jpeg",
            "cover.png",
            "cover.jpg",
            "cover.jpeg",
            "library_600x900.jpg",
        ],
        112,
    ) or Gtk.Image.new_from_icon_name("application-x-executable", Gtk.IconSize.DIALOG)
    frame.pack_start(image, True, True, 0)

    name = Gtk.Label(label=game.name)
    name.set_line_wrap(True)
    name.set_max_width_chars(18)
    name.set_ellipsize(Pango.EllipsizeMode.END)
    name.set_xalign(0.0)

    container.pack_start(frame, True, True, 0)
    container.pack_start(name, False, False, 0)
    sub = _subtitle_label(subtitle)
    if sub:
        container.pack_start(sub, False, False, 0)
    return container


def _gb_cartridge(game: GameEntry, subtitle: str | None) -> Gtk.Widget:
    container = _common_tile_container()
    container.pack_start(_featured_badge(), False, False, 0)

    frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    frame.get_style_context().add_class("cartridge-frame")

    notch = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
    notch.get_style_context().add_class("cartridge-notch")
    frame.pack_start(notch, False, False, 0)

    image = _load_any_image(
        game.visual.asset_dir,
        [
            "cover_custom.png",
            "cover_custom.jpg",
            "cover_custom.jpeg",
            "cartridge_label.png",
            "cartridge_label.jpg",
            "header.jpg",
            "logo.png",
            "cover.png",
            "cover.jpg",
            "library_600x900.jpg",
        ],
        132,
    ) or Gtk.Image.new_from_icon_name("media-optical", Gtk.IconSize.DIALOG)
    frame.pack_start(image, True, True, 0)

    container.pack_start(frame, True, True, 0)

    name = Gtk.Label(label=game.name)
    name.set_line_wrap(True)
    name.set_max_width_chars(18)
    name.set_ellipsize(Pango.EllipsizeMode.END)
    name.set_xalign(0.0)
    container.pack_start(name, False, False, 0)
    sub = _subtitle_label(subtitle)
    if sub:
        container.pack_start(sub, False, False, 0)
    return container


def _switch_cartridge(game: GameEntry, subtitle: str | None) -> Gtk.Widget:
    container = _common_tile_container()
    container.pack_start(_featured_badge(), False, False, 0)

    strip = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
    strip.get_style_context().add_class("switch-strip")
    strip_label = Gtk.Label(label="SWITCH")
    strip_label.get_style_context().add_class("switch-strip-label")
    strip_label.set_xalign(0.0)
    strip.pack_start(strip_label, False, False, 0)

    frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    frame.get_style_context().add_class("cartridge-frame")

    image = _load_any_image(
        game.visual.asset_dir,
        [
            "cover_custom.png",
            "cover_custom.jpg",
            "cover_custom.jpeg",
            "cartridge_label.png",
            "cartridge_label.jpg",
            "header.jpg",
            "logo.png",
            "cover.png",
            "cover.jpg",
            "library_600x900.jpg",
        ],
        132,
    ) or Gtk.Image.new_from_icon_name("media-removable", Gtk.IconSize.DIALOG)
    frame.pack_start(image, True, True, 0)

    container.pack_start(strip, False, False, 0)
    container.pack_start(frame, True, True, 0)

    name = Gtk.Label(label=game.name)
    name.set_line_wrap(True)
    name.set_max_width_chars(18)
    name.set_ellipsize(Pango.EllipsizeMode.END)
    name.set_xalign(0.0)
    container.pack_start(name, False, False, 0)
    sub = _subtitle_label(subtitle)
    if sub:
        container.pack_start(sub, False, False, 0)
    return container


def build_game_widget(game: GameEntry, *, style: str | None = None, subtitle: str | None = None) -> Gtk.Widget:
    style_norm = (style if style is not None else (game.visual.style or "phone_icon")).strip().lower()
    sub = subtitle if subtitle is not None else game.visual.subtitle
    if style_norm == "gb_cartridge":
        inner = _gb_cartridge(game, sub)
    elif style_norm == "switch_cartridge":
        inner = _switch_cartridge(game, sub)
    else:
        inner = _phone_icon(game, sub)

    if game.visual.accent:
        outer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        bar = Gtk.EventBox()
        bar.get_style_context().add_class("game-accent-bar")
        bar.set_size_request(10, -1)
        rgba = Gdk.RGBA()
        if rgba.parse(game.visual.accent):
            try:
                bar.override_background_color(Gtk.StateFlags.NORMAL, rgba)
            except Exception:  # noqa: BLE001
                pass
        outer.pack_start(bar, False, False, 0)
        outer.pack_start(inner, True, True, 0)
        inner = outer

    setattr(inner, "_cosmetic_game", game)
    return inner
