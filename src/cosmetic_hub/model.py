from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class LaunchTarget:
    kind: str  # "steam" | "exec" | "desktop"
    steam_appid: int | None = None
    exec: str | None = None
    args: list[str] | None = None
    working_dir: Path | None = None
    env: dict[str, str] | None = None
    desktop_id: str | None = None
    desktop_file: Path | None = None


@dataclass(frozen=True)
class VisualSpec:
    style: str
    accent: str | None
    asset_dir: Path
    subtitle: str | None = None


@dataclass(frozen=True)
class GameEntry:
    id: str
    name: str
    launch: LaunchTarget
    visual: VisualSpec
    favorite: bool = False
    tags: list[str] | None = None
    category: str | None = None
    description: str | None = None


@dataclass(frozen=True)
class HubConfig:
    title: str
    config_path: Path
    base_dir: Path
    assets_root: Path
    games: list[GameEntry]
