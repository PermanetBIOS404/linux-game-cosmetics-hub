from __future__ import annotations

import re
import shlex
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import gi  # type: ignore

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")

from gi.repository import Gdk, GdkPixbuf, Gtk  # type: ignore  # noqa: E402

from cosmetic_hub.config_store import (  # noqa: E402
    ConfigValidationError,
    can_remove_asset_dir,
    default_asset_dir,
    make_jar_launch_target,
    unique_id,
    validate_entry,
)
from cosmetic_hub.covers import first_existing_image  # noqa: E402
from cosmetic_hub.importers.desktop_import import (  # noqa: E402
    DesktopEntry,
    list_desktop_launchers,
)
from cosmetic_hub.model import GameEntry, HubConfig, LaunchTarget, VisualSpec  # noqa: E402


_DEFAULT_CATEGORIES = [
    "Games",
    "Gaming Apps",
    "Emulator",
    "Launcher",
    "Server",
    "Demo",
    "Tools",
    "Included Content",
]


@dataclass(frozen=True)
class EditorResult:
    entry: GameEntry
    cover_source: Path | None
    fetch_online_cover: bool


def _show_error(parent: Gtk.Window, title: str, message: str) -> None:
    dialog = Gtk.MessageDialog(
        transient_for=parent,
        modal=True,
        message_type=Gtk.MessageType.ERROR,
        buttons=Gtk.ButtonsType.CLOSE,
        text=title,
    )
    dialog.format_secondary_text(message)
    dialog.run()
    dialog.destroy()


def _choose_file(
    parent: Gtk.Window,
    title: str,
    *,
    patterns: list[str] | None = None,
) -> Path | None:
    dialog = Gtk.FileChooserDialog(title=title, parent=parent, action=Gtk.FileChooserAction.OPEN)
    dialog.add_buttons(
        Gtk.STOCK_CANCEL,
        Gtk.ResponseType.CANCEL,
        Gtk.STOCK_OPEN,
        Gtk.ResponseType.OK,
    )
    if patterns:
        file_filter = Gtk.FileFilter()
        file_filter.set_name("Supported files")
        for pattern in patterns:
            file_filter.add_pattern(pattern)
        dialog.add_filter(file_filter)
    response = dialog.run()
    filename = dialog.get_filename() if response == Gtk.ResponseType.OK else None
    dialog.destroy()
    return Path(filename) if filename else None


def _choose_folder(parent: Gtk.Window, title: str) -> Path | None:
    dialog = Gtk.FileChooserDialog(
        title=title,
        parent=parent,
        action=Gtk.FileChooserAction.SELECT_FOLDER,
    )
    dialog.add_buttons(
        Gtk.STOCK_CANCEL,
        Gtk.ResponseType.CANCEL,
        Gtk.STOCK_SELECT,
        Gtk.ResponseType.OK,
    )
    response = dialog.run()
    filename = dialog.get_filename() if response == Gtk.ResponseType.OK else None
    dialog.destroy()
    return Path(filename) if filename else None


def _attach_labeled(grid: Gtk.Grid, row: int, label: str, widget: Gtk.Widget) -> None:
    text = Gtk.Label(label=label)
    text.set_xalign(0.0)
    text.set_valign(Gtk.Align.CENTER)
    grid.attach(text, 0, row, 1, 1)
    grid.attach(widget, 1, row, 1, 1)


def _path_row(entry: Gtk.Entry, button_label: str, callback: Callable[[], None]) -> Gtk.Box:
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    entry.set_hexpand(True)
    button = Gtk.Button(label=button_label)
    button.connect("clicked", lambda *_args: callback())
    box.pack_start(entry, True, True, 0)
    box.pack_start(button, False, False, 0)
    return box


class DesktopPickerDialog(Gtk.Dialog):
    def __init__(self, parent: Gtk.Window) -> None:
        super().__init__(title="Choose Installed Application", transient_for=parent, modal=True)
        self.add_buttons(
            Gtk.STOCK_CANCEL,
            Gtk.ResponseType.CANCEL,
            Gtk.STOCK_OK,
            Gtk.ResponseType.OK,
        )
        self.set_default_size(760, 520)
        self.entries = list_desktop_launchers()
        self.by_key = {(entry.desktop_id, str(entry.path)): entry for entry in self.entries}

        area = self.get_content_area()
        area.set_spacing(8)
        search = Gtk.SearchEntry()
        search.set_placeholder_text("Search installed applications…")
        area.pack_start(search, False, False, 0)

        self.store = Gtk.ListStore(str, str, str, str)
        for entry in sorted(self.entries, key=lambda item: item.name.casefold()):
            self.store.append([entry.name, entry.desktop_id, entry.exec, str(entry.path)])
        self.filtered = self.store.filter_new()
        query = {"text": ""}

        def visible(model: Gtk.TreeModel, tree_iter: Gtk.TreeIter, _data: object = None) -> bool:
            text = query["text"]
            if not text:
                return True
            values = [str(model[tree_iter][column]).casefold() for column in range(4)]
            return any(text in value for value in values)

        self.filtered.set_visible_func(visible)
        def update_search(field: Gtk.SearchEntry) -> None:
            query["text"] = field.get_text().strip().casefold()
            self.filtered.refilter()

        search.connect("search-changed", update_search)

        self.view = Gtk.TreeView(model=self.filtered)
        for index, title in enumerate(["Application", "Desktop ID", "Executable"]):
            renderer = Gtk.CellRendererText()
            column = Gtk.TreeViewColumn(title, renderer, text=index)
            column.set_resizable(True)
            column.set_sort_column_id(index)
            self.view.append_column(column)
        self.view.connect("row-activated", lambda *_args: self.response(Gtk.ResponseType.OK))

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroller.add(self.view)
        area.pack_start(scroller, True, True, 0)
        self.show_all()

    def selected_entry(self) -> DesktopEntry | None:
        model, tree_iter = self.view.get_selection().get_selected()
        if not model or tree_iter is None:
            return None
        return self.by_key.get((model[tree_iter][1], model[tree_iter][3]))


class ItemEditorDialog(Gtk.Dialog):
    def __init__(self, parent: Gtk.Window, cfg: HubConfig, entry: GameEntry | None = None) -> None:
        title = "Edit Hub Item" if entry else "Add Hub Item"
        super().__init__(title=title, transient_for=parent, modal=True)
        self.add_buttons(
            Gtk.STOCK_CANCEL,
            Gtk.ResponseType.CANCEL,
            "Save Item",
            Gtk.ResponseType.OK,
        )
        self.set_default_size(820, 720)
        self.cfg = cfg
        self.original = entry
        self.existing_ids = {game.id for game in cfg.games if not entry or game.id != entry.id}
        self.cover_source: Path | None = None
        self._updating_id = False
        self._updating_asset = False
        self._id_manual = entry is not None
        self._asset_manual = entry is not None

        area = self.get_content_area()
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        grid = Gtk.Grid(column_spacing=12, row_spacing=10)
        grid.set_border_width(14)
        grid.set_hexpand(True)
        scroller.add(grid)
        area.pack_start(scroller, True, True, 0)

        self.name_entry = Gtk.Entry()
        self.name_entry.set_placeholder_text("Example: Minecraft Server or Prism Launcher")
        _attach_labeled(grid, 0, "Display name", self.name_entry)

        self.id_entry = Gtk.Entry()
        regenerate = Gtk.Button(label="Generate")
        regenerate.connect("clicked", lambda *_args: self._regenerate_id())
        id_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        id_box.pack_start(self.id_entry, True, True, 0)
        id_box.pack_start(regenerate, False, False, 0)
        _attach_labeled(grid, 1, "ID", id_box)

        self.type_combo = Gtk.ComboBoxText()
        for key, label in [
            ("steam", "Steam"),
            ("exec", "Executable"),
            ("desktop", "Desktop application"),
            ("jar", "Java / JAR"),
        ]:
            self.type_combo.append(key, label)
        _attach_labeled(grid, 2, "Launch type", self.type_combo)

        self.category_combo = Gtk.ComboBoxText.new_with_entry()
        categories = {*_DEFAULT_CATEGORIES, *(game.category for game in cfg.games if game.category)}
        for category in sorted(categories, key=str.casefold):
            self.category_combo.append_text(category)
        _attach_labeled(grid, 3, "Category", self.category_combo)

        self.subtitle_entry = Gtk.Entry()
        self.subtitle_entry.set_placeholder_text("Optional short label")
        _attach_labeled(grid, 4, "Subtitle", self.subtitle_entry)

        self.tags_entry = Gtk.Entry()
        self.tags_entry.set_placeholder_text("Comma-separated tags")
        _attach_labeled(grid, 5, "Tags", self.tags_entry)

        self.description_entry = Gtk.Entry()
        self.description_entry.set_placeholder_text("Optional description")
        _attach_labeled(grid, 6, "Description", self.description_entry)

        self.favorite_check = Gtk.CheckButton(label="Show this item as a favorite")
        _attach_labeled(grid, 7, "Favorite", self.favorite_check)

        self.style_combo = Gtk.ComboBoxText()
        for style in ["phone_icon", "gb_cartridge", "switch_cartridge"]:
            self.style_combo.append(style, style)
        self.style_combo.set_active_id("phone_icon")
        _attach_labeled(grid, 8, "Visual style", self.style_combo)

        self.accent_check = Gtk.CheckButton(label="Use accent")
        self.accent_color = Gtk.ColorButton()
        accent_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        accent_box.pack_start(self.accent_check, False, False, 0)
        accent_box.pack_start(self.accent_color, False, False, 0)
        _attach_labeled(grid, 9, "Accent", accent_box)

        self.asset_entry = Gtk.Entry()
        _attach_labeled(
            grid,
            10,
            "Asset folder",
            _path_row(self.asset_entry, "Choose Folder…", self._choose_asset_folder),
        )

        self.launch_stack = Gtk.Stack()
        self.launch_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self._build_launch_pages()
        launch_frame = Gtk.Frame(label="Launch settings")
        launch_frame.add(self.launch_stack)
        grid.attach(launch_frame, 0, 11, 2, 1)

        cover_frame = Gtk.Frame(label="Cover")
        cover_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        cover_box.set_border_width(10)
        self.cover_preview = Gtk.Image.new_from_icon_name("image-x-generic", Gtk.IconSize.DIALOG)
        self.cover_preview.set_size_request(180, 230)
        cover_actions = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        choose_cover = Gtk.Button(label="Choose Custom Cover…")
        choose_cover.connect("clicked", lambda *_args: self._choose_cover())
        self.cover_label = Gtk.Label(label="No custom cover selected")
        self.cover_label.set_xalign(0.0)
        self.cover_label.set_line_wrap(True)
        self.online_cover_check = Gtk.CheckButton(label="Fetch/generate online cover after Save")
        online_hint = Gtk.Label(
            label="Uses the Hub's existing Steam-art generator; existing custom covers remain preferred."
        )
        online_hint.set_xalign(0.0)
        online_hint.set_line_wrap(True)
        cover_actions.pack_start(choose_cover, False, False, 0)
        cover_actions.pack_start(self.cover_label, False, False, 0)
        cover_actions.pack_start(self.online_cover_check, False, False, 0)
        cover_actions.pack_start(online_hint, False, False, 0)
        cover_box.pack_start(self.cover_preview, False, False, 0)
        cover_box.pack_start(cover_actions, True, True, 0)
        cover_frame.add(cover_box)
        grid.attach(cover_frame, 0, 12, 2, 1)

        self.name_entry.connect("changed", self._name_changed)
        self.id_entry.connect("changed", self._id_changed)
        self.asset_entry.connect("changed", self._asset_changed)
        self.type_combo.connect("changed", self._type_changed)
        self._populate(entry)
        self.show_all()
        self._type_changed(self.type_combo)

    def _build_launch_pages(self) -> None:
        self.steam_appid = Gtk.Entry()
        self.steam_appid.set_placeholder_text("Example: 413150")
        steam_grid = Gtk.Grid(column_spacing=12, row_spacing=8, margin=10)
        _attach_labeled(steam_grid, 0, "Steam AppID", self.steam_appid)
        self.launch_stack.add_titled(steam_grid, "steam", "Steam")

        self.exec_path = Gtk.Entry()
        self.exec_args = Gtk.Entry()
        self.exec_args.set_placeholder_text("Shell-style arguments; paths with spaces may be quoted")
        self.exec_working_dir = Gtk.Entry()
        self.exec_env = Gtk.TextView()
        self.exec_env.set_wrap_mode(Gtk.WrapMode.NONE)
        env_scroller = Gtk.ScrolledWindow()
        env_scroller.set_min_content_height(80)
        env_scroller.add(self.exec_env)
        exec_grid = Gtk.Grid(column_spacing=12, row_spacing=8, margin=10)
        _attach_labeled(
            exec_grid,
            0,
            "Executable",
            _path_row(self.exec_path, "Choose File…", self._choose_executable),
        )
        _attach_labeled(exec_grid, 1, "Arguments", self.exec_args)
        _attach_labeled(
            exec_grid,
            2,
            "Working directory",
            _path_row(self.exec_working_dir, "Choose Folder…", self._choose_exec_working_dir),
        )
        _attach_labeled(exec_grid, 3, "Environment (NAME=VALUE)", env_scroller)
        self.launch_stack.add_titled(exec_grid, "exec", "Executable")

        self.desktop_id = Gtk.Entry()
        self.desktop_id.set_placeholder_text("Example: org.prismlauncher.PrismLauncher")
        self.desktop_file = Gtk.Entry()
        installed_button = Gtk.Button(label="Browse Installed Apps…")
        installed_button.connect("clicked", lambda *_args: self._choose_installed_desktop())
        desktop_id_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        desktop_id_box.pack_start(self.desktop_id, True, True, 0)
        desktop_id_box.pack_start(installed_button, False, False, 0)
        desktop_grid = Gtk.Grid(column_spacing=12, row_spacing=8, margin=10)
        _attach_labeled(desktop_grid, 0, "Desktop ID", desktop_id_box)
        _attach_labeled(
            desktop_grid,
            1,
            "Desktop file",
            _path_row(self.desktop_file, "Choose .desktop…", self._choose_desktop_file),
        )
        desktop_hint = Gtk.Label(
            label="Choose an installed app for a portable desktop ID, or select a specific .desktop file."
        )
        desktop_hint.set_xalign(0.0)
        desktop_hint.set_line_wrap(True)
        desktop_grid.attach(desktop_hint, 1, 2, 1, 1)
        self.launch_stack.add_titled(desktop_grid, "desktop", "Desktop application")

        self.java_path = Gtk.Entry()
        self.jar_path = Gtk.Entry()
        self.jar_args = Gtk.Entry()
        self.jar_args.set_placeholder_text("Arguments passed after the JAR")
        self.jar_working_dir = Gtk.Entry()
        jar_grid = Gtk.Grid(column_spacing=12, row_spacing=8, margin=10)
        _attach_labeled(
            jar_grid,
            0,
            "Java executable",
            _path_row(self.java_path, "Choose Java…", self._choose_java),
        )
        _attach_labeled(
            jar_grid,
            1,
            "JAR file",
            _path_row(self.jar_path, "Choose JAR…", self._choose_jar),
        )
        _attach_labeled(jar_grid, 2, "JAR arguments", self.jar_args)
        _attach_labeled(
            jar_grid,
            3,
            "Working directory",
            _path_row(self.jar_working_dir, "Choose Folder…", self._choose_jar_working_dir),
        )
        self.launch_stack.add_titled(jar_grid, "jar", "Java / JAR")

    def _populate(self, entry: GameEntry | None) -> None:
        self.java_path.set_text(shutil.which("java") or "java")
        if entry is None:
            generated = unique_id("item", self.existing_ids)
            self._set_id(generated)
            self._set_asset(default_asset_dir(self.cfg, generated))
            self.type_combo.set_active_id("steam")
            self.accent_check.set_active(False)
            return

        self.name_entry.set_text(entry.name)
        self._set_id(entry.id)
        self._set_asset(entry.visual.asset_dir)
        category_entry = self.category_combo.get_child()
        if isinstance(category_entry, Gtk.Entry):
            category_entry.set_text(entry.category or "")
        self.subtitle_entry.set_text(entry.visual.subtitle or "")
        self.tags_entry.set_text(", ".join(entry.tags or []))
        self.description_entry.set_text(entry.description or "")
        self.favorite_check.set_active(entry.favorite)
        self.style_combo.set_active_id(entry.visual.style or "phone_icon")
        if entry.visual.accent:
            color = Gdk.RGBA()
            if color.parse(entry.visual.accent):
                self.accent_color.set_rgba(color)
                self.accent_check.set_active(True)

        launch = entry.launch
        if launch.kind == "steam":
            self.type_combo.set_active_id("steam")
            self.steam_appid.set_text(str(launch.steam_appid or ""))
        elif launch.kind == "desktop":
            self.type_combo.set_active_id("desktop")
            self.desktop_id.set_text(launch.desktop_id or "")
            self.desktop_file.set_text(str(launch.desktop_file or ""))
        elif launch.args and launch.args[:1] == ["-jar"] and len(launch.args) >= 2:
            self.type_combo.set_active_id("jar")
            self.java_path.set_text(launch.exec or "java")
            self.jar_path.set_text(launch.args[1])
            self.jar_args.set_text(shlex.join(launch.args[2:]))
            self.jar_working_dir.set_text(str(launch.working_dir or ""))
        else:
            self.type_combo.set_active_id("exec")
            self.exec_path.set_text(launch.exec or "")
            self.exec_args.set_text(shlex.join(launch.args or []))
            self.exec_working_dir.set_text(str(launch.working_dir or ""))
            env_text = "\n".join(f"{key}={value}" for key, value in (launch.env or {}).items())
            self.exec_env.get_buffer().set_text(env_text)

        existing_cover = first_existing_image(entry.visual.asset_dir)
        if existing_cover:
            self.cover_label.set_text(f"Current cover: {existing_cover.name}")
            self._set_preview(existing_cover)

    def _set_id(self, value: str) -> None:
        self._updating_id = True
        self.id_entry.set_text(value)
        self._updating_id = False

    def _set_asset(self, path: Path) -> None:
        self._updating_asset = True
        self.asset_entry.set_text(str(path))
        self._updating_asset = False

    def _regenerate_id(self) -> None:
        self._id_manual = False
        generated = unique_id(self.name_entry.get_text(), self.existing_ids)
        self._set_id(generated)
        if self.original is None and not self._asset_manual:
            self._set_asset(default_asset_dir(self.cfg, generated))

    def _name_changed(self, _entry: Gtk.Entry) -> None:
        if self.original is None and not self._id_manual:
            self._regenerate_id()

    def _id_changed(self, _entry: Gtk.Entry) -> None:
        if not self._updating_id:
            self._id_manual = True
        if self.original is None and not self._asset_manual:
            self._set_asset(default_asset_dir(self.cfg, self.id_entry.get_text().strip() or "item"))

    def _asset_changed(self, _entry: Gtk.Entry) -> None:
        if not self._updating_asset:
            self._asset_manual = True

    def _type_changed(self, _combo: Gtk.ComboBoxText) -> None:
        launch_type = self.type_combo.get_active_id() or "steam"
        self.launch_stack.set_visible_child_name(launch_type)
        is_steam = launch_type == "steam"
        self.online_cover_check.set_sensitive(is_steam)
        if not is_steam:
            self.online_cover_check.set_active(False)

    def _choose_executable(self) -> None:
        chosen = _choose_file(self, "Choose Executable")
        if chosen:
            self.exec_path.set_text(str(chosen))
            if not self.exec_working_dir.get_text():
                self.exec_working_dir.set_text(str(chosen.parent))

    def _choose_exec_working_dir(self) -> None:
        chosen = _choose_folder(self, "Choose Working Directory")
        if chosen:
            self.exec_working_dir.set_text(str(chosen))

    def _choose_java(self) -> None:
        chosen = _choose_file(self, "Choose Java Executable")
        if chosen:
            self.java_path.set_text(str(chosen))

    def _choose_jar(self) -> None:
        chosen = _choose_file(self, "Choose JAR", patterns=["*.jar", "*.JAR"])
        if chosen:
            self.jar_path.set_text(str(chosen))
            if not self.jar_working_dir.get_text():
                self.jar_working_dir.set_text(str(chosen.parent))

    def _choose_jar_working_dir(self) -> None:
        chosen = _choose_folder(self, "Choose JAR Working Directory")
        if chosen:
            self.jar_working_dir.set_text(str(chosen))

    def _choose_asset_folder(self) -> None:
        chosen = _choose_folder(self, "Choose Hub Asset Folder")
        if chosen:
            self.asset_entry.set_text(str(chosen))

    def _choose_installed_desktop(self) -> None:
        picker = DesktopPickerDialog(self)
        response = picker.run()
        chosen = picker.selected_entry() if response == Gtk.ResponseType.OK else None
        picker.destroy()
        if chosen:
            self.desktop_id.set_text(chosen.desktop_id)
            self.desktop_file.set_text("")
            if not self.name_entry.get_text().strip():
                self.name_entry.set_text(chosen.name)

    def _choose_desktop_file(self) -> None:
        chosen = _choose_file(self, "Choose Desktop Entry", patterns=["*.desktop"])
        if chosen:
            self.desktop_file.set_text(str(chosen))
            self.desktop_id.set_text("")

    def _choose_cover(self) -> None:
        chosen = _choose_file(
            self,
            "Choose Custom Cover",
            patterns=["*.png", "*.jpg", "*.jpeg", "*.webp", "*.bmp"],
        )
        if chosen:
            self.cover_source = chosen
            self.cover_label.set_text(f"Selected: {chosen}")
            self._set_preview(chosen)

    def _set_preview(self, image_path: Path) -> None:
        try:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(image_path), 180, 230, True)
            self.cover_preview.set_from_pixbuf(pixbuf)
        except Exception:
            self.cover_preview.set_from_icon_name("image-missing", Gtk.IconSize.DIALOG)

    def _parse_args(self, value: str, label: str) -> list[str]:
        try:
            return shlex.split(value)
        except ValueError as exc:
            raise ConfigValidationError(f"{label} could not be parsed: {exc}") from exc

    def _parse_env(self) -> dict[str, str] | None:
        buffer = self.exec_env.get_buffer()
        text = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True)
        result: dict[str, str] = {}
        for number, raw in enumerate(text.splitlines(), start=1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                raise ConfigValidationError(f"Environment line {number} must use NAME=VALUE.")
            key, value = line.split("=", 1)
            key = key.strip()
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
                raise ConfigValidationError(f"Invalid environment variable name on line {number}: {key}")
            result[key] = value
        return result or None

    def collect(self) -> EditorResult:
        name = self.name_entry.get_text().strip()
        entry_id = self.id_entry.get_text().strip()
        if entry_id in self.existing_ids:
            raise ConfigValidationError(f"An item with ID '{entry_id}' already exists.")

        category_widget = self.category_combo.get_child()
        category = category_widget.get_text().strip() if isinstance(category_widget, Gtk.Entry) else ""
        tags = [tag.strip() for tag in self.tags_entry.get_text().split(",") if tag.strip()]
        asset_text = self.asset_entry.get_text().strip()
        if not asset_text:
            raise ConfigValidationError("Asset folder is required.")
        asset_dir = Path(asset_text).expanduser()
        if not asset_dir.is_absolute():
            asset_dir = self.cfg.base_dir / asset_dir

        launch_type = self.type_combo.get_active_id() or "steam"
        if launch_type == "steam":
            try:
                appid = int(self.steam_appid.get_text().strip())
            except ValueError as exc:
                raise ConfigValidationError("Steam AppID must be a number.") from exc
            launch = LaunchTarget(kind="steam", steam_appid=appid)
        elif launch_type == "exec":
            working_text = self.exec_working_dir.get_text().strip()
            launch = LaunchTarget(
                kind="exec",
                exec=self.exec_path.get_text().strip(),
                args=self._parse_args(self.exec_args.get_text(), "Executable arguments"),
                working_dir=Path(working_text).expanduser() if working_text else None,
                env=self._parse_env(),
            )
        elif launch_type == "desktop":
            desktop_id = self.desktop_id.get_text().strip() or None
            desktop_file_text = self.desktop_file.get_text().strip()
            launch = LaunchTarget(
                kind="desktop",
                desktop_id=desktop_id if not desktop_file_text else None,
                desktop_file=Path(desktop_file_text).expanduser() if desktop_file_text else None,
            )
        else:
            jar_text = self.jar_path.get_text().strip()
            if not jar_text:
                raise ConfigValidationError("JAR file is required.")
            working_text = self.jar_working_dir.get_text().strip()
            launch = make_jar_launch_target(
                self.java_path.get_text().strip(),
                Path(jar_text).expanduser(),
                self._parse_args(self.jar_args.get_text(), "JAR arguments"),
                Path(working_text).expanduser() if working_text else None,
            )

        accent = None
        if self.accent_check.get_active():
            color = self.accent_color.get_rgba()
            accent = "#{:02X}{:02X}{:02X}".format(
                round(color.red * 255),
                round(color.green * 255),
                round(color.blue * 255),
            )
        entry = GameEntry(
            id=entry_id,
            name=name,
            launch=launch,
            visual=VisualSpec(
                style=self.style_combo.get_active_id() or "phone_icon",
                accent=accent,
                asset_dir=asset_dir,
                subtitle=self.subtitle_entry.get_text().strip() or None,
            ),
            favorite=self.favorite_check.get_active(),
            tags=tags or None,
            category=category or None,
            description=self.description_entry.get_text().strip() or None,
        )
        validate_entry(entry)
        return EditorResult(
            entry=entry,
            cover_source=self.cover_source,
            fetch_online_cover=self.online_cover_check.get_active() and launch_type == "steam",
        )


def run_item_editor(
    parent: Gtk.Window,
    cfg: HubConfig,
    entry: GameEntry | None = None,
) -> EditorResult | None:
    dialog = ItemEditorDialog(parent, cfg, entry)
    while True:
        response = dialog.run()
        if response != Gtk.ResponseType.OK:
            dialog.destroy()
            return None
        try:
            result = dialog.collect()
        except ConfigValidationError as exc:
            _show_error(dialog, "Could not save item", str(exc))
            continue
        dialog.destroy()
        return result


class LibraryManagerDialog(Gtk.Dialog):
    def __init__(
        self,
        parent: Gtk.Window,
        get_config: Callable[[], HubConfig],
        save_item: Callable[[str | None, EditorResult], None],
        remove_item: Callable[[GameEntry, bool], None],
        entry_for_edit: Callable[[GameEntry], GameEntry] | None = None,
        initial_id: str | None = None,
    ) -> None:
        super().__init__(title="Library Manager", transient_for=parent, modal=True)
        self.add_button(Gtk.STOCK_CLOSE, Gtk.ResponseType.CLOSE)
        self.set_default_size(900, 570)
        self.get_config = get_config
        self.save_item = save_item
        self.remove_item = remove_item
        self.entry_for_edit = entry_for_edit or (lambda entry: entry)

        area = self.get_content_area()
        area.set_spacing(8)
        intro = Gtk.Label(
            label="Add games, emulators, launchers, servers, demos, tools, and other gaming software."
        )
        intro.set_xalign(0.0)
        area.pack_start(intro, False, False, 0)

        search = Gtk.SearchEntry()
        search.set_placeholder_text("Search library items…")
        area.pack_start(search, False, False, 0)

        content = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.store = Gtk.ListStore(str, str, str, str)
        self.filtered = self.store.filter_new()
        query = {"text": ""}

        def visible(model: Gtk.TreeModel, tree_iter: Gtk.TreeIter, _data: object = None) -> bool:
            text = query["text"]
            return not text or any(text in str(model[tree_iter][col]).casefold() for col in range(4))

        self.filtered.set_visible_func(visible)
        def update_search(field: Gtk.SearchEntry) -> None:
            query["text"] = field.get_text().strip().casefold()
            self.filtered.refilter()

        search.connect("search-changed", update_search)
        self.view = Gtk.TreeView(model=self.filtered)
        for index, title in enumerate(["Name", "Type", "Category", "ID"]):
            renderer = Gtk.CellRendererText()
            column = Gtk.TreeViewColumn(title, renderer, text=index)
            column.set_resizable(True)
            column.set_sort_column_id(index)
            self.view.append_column(column)
        self.view.connect("row-activated", lambda *_args: self._edit())
        self.view.get_selection().connect("changed", lambda *_args: self._sync_buttons())

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroller.add(self.view)
        content.pack_start(scroller, True, True, 0)

        actions = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        add_button = Gtk.Button(label="Add Item…")
        add_button.connect("clicked", lambda *_args: self._add())
        self.edit_button = Gtk.Button(label="Edit Item…")
        self.edit_button.connect("clicked", lambda *_args: self._edit())
        self.remove_button = Gtk.Button(label="Remove Item…")
        self.remove_button.connect("clicked", lambda *_args: self._remove())
        actions.pack_start(add_button, False, False, 0)
        actions.pack_start(self.edit_button, False, False, 0)
        actions.pack_start(self.remove_button, False, False, 0)
        content.pack_start(actions, False, False, 0)
        area.pack_start(content, True, True, 0)
        self._refresh(initial_id)
        self.show_all()

    def _selected_id(self) -> str | None:
        model, tree_iter = self.view.get_selection().get_selected()
        return model[tree_iter][3] if model and tree_iter is not None else None

    def _selected_entry(self) -> GameEntry | None:
        entry_id = self._selected_id()
        return next((entry for entry in self.get_config().games if entry.id == entry_id), None)

    def _sync_buttons(self) -> None:
        active = self._selected_id() is not None
        self.edit_button.set_sensitive(active)
        self.remove_button.set_sensitive(active)

    def _refresh(self, select_id: str | None = None) -> None:
        self.store.clear()
        for entry in sorted(self.get_config().games, key=lambda item: item.name.casefold()):
            self.store.append([entry.name, entry.launch.kind, entry.category or "", entry.id])
        self._sync_buttons()
        if select_id:
            for row in self.filtered:
                if row[3] == select_id:
                    self.view.get_selection().select_iter(row.iter)
                    break

    def _add(self) -> None:
        result = run_item_editor(self, self.get_config())
        if not result:
            return
        try:
            self.save_item(None, result)
            self._refresh(result.entry.id)
        except Exception as exc:  # noqa: BLE001
            _show_error(self, "Could not add item", str(exc))

    def _edit(self) -> None:
        current = self._selected_entry()
        if not current:
            return
        result = run_item_editor(self, self.get_config(), self.entry_for_edit(current))
        if not result:
            return
        try:
            self.save_item(current.id, result)
            self._refresh(result.entry.id)
        except Exception as exc:  # noqa: BLE001
            _show_error(self, "Could not edit item", str(exc))

    def _remove(self) -> None:
        entry = self._selected_entry()
        if not entry:
            return
        confirmation = Gtk.MessageDialog(
            transient_for=self,
            modal=True,
            message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.NONE,
            text=f"Remove {entry.name} from the Hub?",
        )
        confirmation.format_secondary_text(
            "This removes only the Hub entry. It will not uninstall the application, delete a game, "
            "or remove a server/world."
        )
        confirmation.add_buttons(
            Gtk.STOCK_CANCEL,
            Gtk.ResponseType.CANCEL,
            "Remove from Hub",
            Gtk.ResponseType.OK,
        )
        remove_assets = Gtk.CheckButton(label="Also remove this item's Hub cover/assets")
        safe, reason = can_remove_asset_dir(self.get_config(), entry)
        remove_assets.set_sensitive(safe)
        if reason:
            remove_assets.set_tooltip_text(reason)
        confirmation.get_message_area().pack_end(remove_assets, False, False, 8)
        confirmation.show_all()
        response = confirmation.run()
        delete_assets = remove_assets.get_active() and safe
        confirmation.destroy()
        if response != Gtk.ResponseType.OK:
            return
        try:
            self.remove_item(entry, delete_assets)
            self._refresh()
        except Exception as exc:  # noqa: BLE001
            _show_error(self, "Could not remove item", str(exc))


def show_library_manager(
    parent: Gtk.Window,
    get_config: Callable[[], HubConfig],
    save_item: Callable[[str | None, EditorResult], None],
    remove_item: Callable[[GameEntry, bool], None],
    entry_for_edit: Callable[[GameEntry], GameEntry] | None = None,
    initial_id: str | None = None,
) -> None:
    dialog = LibraryManagerDialog(
        parent,
        get_config,
        save_item,
        remove_item,
        entry_for_edit,
        initial_id,
    )
    dialog.run()
    dialog.destroy()
