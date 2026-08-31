from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import unicodedata
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from cosmetic_hub.config import load_hub_config
from cosmetic_hub.model import GameEntry, HubConfig, LaunchTarget


_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


class ConfigValidationError(ValueError):
    """A user-correctable problem with a Hub config or entry."""


def slugify_id(display_name: str) -> str:
    normalized = unicodedata.normalize("NFKD", display_name)
    ascii_name = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "_", ascii_name).strip("_")
    return slug or "item"


def unique_id(display_name: str, existing_ids: set[str] | list[str]) -> str:
    existing = set(existing_ids)
    base = slugify_id(display_name)
    if base not in existing:
        return base
    suffix = 2
    while f"{base}_{suffix}" in existing:
        suffix += 1
    return f"{base}_{suffix}"


def validate_entry(entry: GameEntry) -> None:
    if not entry.id or not _ID_RE.fullmatch(entry.id):
        raise ConfigValidationError(
            "ID must start with a letter or number and contain only letters, numbers, '.', '-', or '_'."
        )
    if not entry.name.strip():
        raise ConfigValidationError("Display name is required.")
    if not entry.visual.style.strip():
        raise ConfigValidationError("Visual style is required.")
    if not str(entry.visual.asset_dir).strip():
        raise ConfigValidationError("Asset directory is required.")

    launch = entry.launch
    if launch.kind == "steam":
        if launch.steam_appid is None or launch.steam_appid <= 0:
            raise ConfigValidationError("Steam AppID must be a positive number.")
    elif launch.kind == "exec":
        if not launch.exec or not launch.exec.strip():
            raise ConfigValidationError("Executable path is required.")
        if launch.args is not None and any(not isinstance(arg, str) for arg in launch.args):
            raise ConfigValidationError("Executable arguments must be strings.")
        if launch.env is not None and any(
            not isinstance(key, str) or not key or not isinstance(value, str)
            for key, value in launch.env.items()
        ):
            raise ConfigValidationError("Environment overrides must be NAME=VALUE strings.")
    elif launch.kind == "desktop":
        if not launch.desktop_id and not launch.desktop_file:
            raise ConfigValidationError("Choose an installed desktop application or a .desktop file.")
    else:
        raise ConfigValidationError(f"Unsupported launch kind: {launch.kind}")


def validate_hub_config(cfg: HubConfig) -> None:
    seen: set[str] = set()
    for entry in cfg.games:
        validate_entry(entry)
        if entry.id in seen:
            raise ConfigValidationError(f"Duplicate entry ID: {entry.id}")
        seen.add(entry.id)


def default_asset_dir(cfg: HubConfig, entry_id: str) -> Path:
    root = cfg.assets_root if cfg.assets_root.is_absolute() else cfg.base_dir / cfg.assets_root
    return root / "games" / entry_id


def add_entry(cfg: HubConfig, entry: GameEntry) -> HubConfig:
    validate_entry(entry)
    if any(current.id == entry.id for current in cfg.games):
        raise ConfigValidationError(f"An item with ID '{entry.id}' already exists.")
    updated = replace(cfg, games=[*cfg.games, entry])
    validate_hub_config(updated)
    return updated


def edit_entry(cfg: HubConfig, original_id: str, entry: GameEntry) -> HubConfig:
    validate_entry(entry)
    if not any(current.id == original_id for current in cfg.games):
        raise ConfigValidationError(f"Item not found: {original_id}")
    if entry.id != original_id and any(current.id == entry.id for current in cfg.games):
        raise ConfigValidationError(f"An item with ID '{entry.id}' already exists.")
    games = [entry if current.id == original_id else current for current in cfg.games]
    updated = replace(cfg, games=games)
    validate_hub_config(updated)
    return updated


def remove_entry(cfg: HubConfig, entry_id: str) -> tuple[HubConfig, GameEntry]:
    removed = next((entry for entry in cfg.games if entry.id == entry_id), None)
    if removed is None:
        raise ConfigValidationError(f"Item not found: {entry_id}")
    updated = replace(cfg, games=[entry for entry in cfg.games if entry.id != entry_id])
    validate_hub_config(updated)
    return updated, removed


def make_jar_launch_target(
    java_executable: str,
    jar_path: Path,
    args: list[str] | None = None,
    working_dir: Path | None = None,
) -> LaunchTarget:
    return LaunchTarget(
        kind="exec",
        exec=java_executable,
        args=["-jar", str(jar_path), *(args or [])],
        working_dir=working_dir,
    )


def _toml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _toml_string_list(values: list[str]) -> str:
    return "[" + ", ".join(_toml_string(value) for value in values) + "]"


def _path_for_config(path: Path, base_dir: Path) -> str:
    if not path.is_absolute():
        return str(path)
    try:
        return str(path.relative_to(base_dir))
    except ValueError:
        return str(path)


def render_hub_config(cfg: HubConfig, *, header: list[str] | None = None) -> str:
    validate_hub_config(cfg)
    lines = list(header or ["# Managed by Linux Game Cosmetics Hub"])
    if lines:
        lines.append("")
    lines.extend(
        [
            "[hub]",
            f"title = {_toml_string(cfg.title)}",
            "",
            "[paths]",
            f"assets_root = {_toml_string(_path_for_config(cfg.assets_root, cfg.base_dir))}",
            "",
        ]
    )

    for entry in cfg.games:
        launch = entry.launch
        lines.extend(
            [
                "[[game]]",
                f"id = {_toml_string(entry.id)}",
                f"name = {_toml_string(entry.name)}",
                f"launch_kind = {_toml_string(launch.kind)}",
            ]
        )
        if launch.kind == "steam":
            lines.append(f"steam_appid = {launch.steam_appid}")
        elif launch.kind == "exec":
            lines.append(f"exec = {_toml_string(launch.exec or '')}")
            lines.append(f"args = {_toml_string_list(launch.args or [])}")
            if launch.working_dir:
                lines.append(f"working_dir = {_toml_string(str(launch.working_dir))}")
            if launch.env:
                pairs = ", ".join(
                    f"{_toml_string(key)} = {_toml_string(value)}"
                    for key, value in launch.env.items()
                )
                lines.append(f"env = {{ {pairs} }}")
        elif launch.kind == "desktop":
            if launch.desktop_id:
                lines.append(f"desktop_id = {_toml_string(launch.desktop_id)}")
            if launch.desktop_file:
                lines.append(f"desktop_file = {_toml_string(str(launch.desktop_file))}")

        if entry.favorite:
            lines.append("favorite = true")
        if entry.tags:
            lines.append(f"tags = {_toml_string_list(entry.tags)}")
        if entry.category:
            lines.append(f"category = {_toml_string(entry.category)}")
        if entry.description:
            lines.append(f"description = {_toml_string(entry.description)}")

        lines.extend(["", "[game.visual]", f"style = {_toml_string(entry.visual.style)}"])
        if entry.visual.accent:
            lines.append(f"accent = {_toml_string(entry.visual.accent)}")
        if entry.visual.subtitle:
            lines.append(f"subtitle = {_toml_string(entry.visual.subtitle)}")
        asset_path = _path_for_config(entry.visual.asset_dir, cfg.base_dir)
        lines.extend([f"asset_dir = {_toml_string(asset_path)}", ""])

    return "\n".join(lines).rstrip() + "\n"


def write_hub_config_atomic(
    cfg: HubConfig,
    *,
    create_backup: bool = True,
    header: list[str] | None = None,
) -> Path | None:
    """Validate and atomically replace cfg.config_path, returning the backup path."""
    validate_hub_config(cfg)
    destination = cfg.config_path
    destination.parent.mkdir(parents=True, exist_ok=True)
    text = render_hub_config(cfg, header=header)
    old_mode = destination.stat().st_mode & 0o777 if destination.exists() else 0o600
    temp_path: Path | None = None
    backup_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temp_path = Path(handle.name)
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        temp_path.chmod(old_mode)

        # Parsing the exact staged bytes catches serializer errors before replacement.
        staged = load_hub_config(temp_path)
        validate_hub_config(staged)
        if [entry.id for entry in staged.games] != [entry.id for entry in cfg.games]:
            raise ConfigValidationError("Staged config did not preserve the library entry order.")

        if create_backup and destination.exists():
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            backup_path = destination.with_name(f"{destination.name}.backup-{stamp}")
            shutil.copy2(destination, backup_path)

        os.replace(temp_path, destination)
        temp_path = None
        try:
            directory_fd = os.open(destination.parent, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except OSError:
            pass
        return backup_path
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def can_remove_asset_dir(cfg: HubConfig, entry: GameEntry) -> tuple[bool, str]:
    root = default_asset_dir(cfg, "placeholder").parent.resolve()
    candidate = entry.visual.asset_dir.resolve()
    if candidate == root or not candidate.is_relative_to(root):
        return False, "The asset folder is outside the Hub-owned games asset directory."
    shared = [
        game.name
        for game in cfg.games
        if game.id != entry.id and game.visual.asset_dir.resolve() == candidate
    ]
    if shared:
        return False, "The asset folder is shared with: " + ", ".join(shared)
    return True, ""
